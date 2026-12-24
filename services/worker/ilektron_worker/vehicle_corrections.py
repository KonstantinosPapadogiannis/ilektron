"""``config/vehicles_corrections.yaml`` over the rows of Open EV Data (task A, ADR 0023).

The source is frozen and gives 426 cars their battery size as DC power, some of them a
second copy of a car it has right. The file, keyed by the source's id, either corrects a
row from the maker's own documents or says which row it duplicates; a duplicate is not
imported. It is checked strictly, since we write it: a bad entry stops the import.

The curve of a corrected row says where it comes from (``dc_curve_basis``):

- ``official``: read off a chart the maker publishes, for this car or for a sister model
  with the same battery and DC maximum (``charts``);
- ``twin``: the curve of another row of the source with the same DC maximum;
- ``fitted``: an estimate, from the official peak and the official charge time;
- ``scaled``: an estimate, the row's own shape under the official peak.

``dc_max_kw: null`` says the car has no DC charging, whatever the source gives it.

``dc_curve_is_default`` is what the site shows as "εκτιμώμενη καμπύλη". Besides the
estimates above, it is set on two kinds of row nobody has corrected: a curve that follows
one of the source's formulas, and a DC maximum equal to the battery.
"""

from __future__ import annotations

import datetime as dt
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlsplit

import yaml

from ilektron_worker.vehicle_curves import (
    ChargeTime,
    fitted_curve,
    is_formula_curve,
    scaled_curve,
)
from ilektron_worker.vehicle_rows import (
    OBC_KW_MAX,
    USABLE_KWH_MAX,
    YEAR_RANGE,
    CurvePoint,
    VehicleRow,
    VehiclesError,
    number_or_none,
    parse_curve,
    text_or_none,
)

DEFAULT_CORRECTIONS_PATH = Path("config/vehicles_corrections.yaml")

CurveBasis = Literal["official", "twin", "fitted", "scaled"]
CURVE_BASES = ("official", "twin", "fitted", "scaled")
# Which key each basis needs; it may not appear under another basis. ``charge_time`` may:
# it is then only a check on the curve.
BASIS_KEYS = {"official": "chart", "twin": "dc_curve_from"}

FIELDS = frozenset({"model", "variant", "release_year", "usable_kwh", "obc_kw", "dc_max_kw"})
CORRECTION_KEYS = FIELDS | {
    "dc_curve_basis", "chart", "dc_curve_from", "charge_time", "source_url", "retrieved", "notes",
}  # fmt: skip
CHART_KEYS = frozenset({
    "source_url", "sha256", "retrieved", "usable_kwh", "dc_max_kw", "points", "notes",
})  # fmt: skip

# Useful to compare with, never a source (Konstantinos, 24/12/2026).
NOT_A_MAKER = ("ev-database.org", "fastnedcharging.com", "abetterrouteplanner.com", "wikipedia.org")


@dataclass(frozen=True)
class Chart:
    name: str
    usable_kwh: float
    dc_max_kw: float
    points: tuple[CurvePoint, ...]


@dataclass(frozen=True)
class Correction:
    # Only the fields the entry names; a null variant clears it.
    fields: Mapping[str, Any]
    dc_curve_basis: CurveBasis | None
    chart: Chart | None
    dc_curve_from: uuid.UUID | None
    charge_time: ChargeTime | None
    retrieved: dt.date


@dataclass(frozen=True)
class Corrections:
    changes: Mapping[uuid.UUID, Correction] = field(default_factory=dict)
    # a hidden row -> the row of the same car that stays
    hidden: Mapping[uuid.UUID, uuid.UUID] = field(default_factory=dict)


@dataclass
class CorrectionReport:
    corrected: int = 0
    hidden: int = 0
    formula_curves: int = 0
    battery_as_power: int = 0


class _UniqueKeyLoader(yaml.SafeLoader):
    """PyYAML keeps the last of two equal keys; here the first would be lost unseen."""


def _unique_mapping(loader: _UniqueKeyLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    keys = [loader.construct_object(k, deep=True) for k, _ in node.value]
    for key in keys:
        if keys.count(key) > 1:
            raise VehiclesError(f"key {key} repeats, line {node.start_mark.line + 1}")
    return cast(dict[Any, Any], loader.construct_mapping(node, deep=True))


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def _mapping(value: Any, where: str) -> Mapping[Any, Any]:
    if not isinstance(value, Mapping):
        raise VehiclesError(f"{where} must be a mapping")
    return value


def _known(entry: Mapping[Any, Any], keys: frozenset[str], where: str) -> None:
    unknown = set(entry) - keys
    if unknown:
        raise VehiclesError(f"{where}: unknown keys {sorted(map(str, unknown))}")


def _uuid(value: Any, where: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise VehiclesError(f"{where}: {value} is not a UUID") from None


def _provenance(entry: Mapping[Any, Any], where: str) -> dt.date:
    """Checks ``source_url`` and returns ``retrieved``."""
    url = urlsplit(str(entry.get("source_url") or ""))
    if url.scheme != "https" or not url.hostname:
        raise VehiclesError(f"{where}: source_url must be an https URL")
    if any(url.hostname == host or url.hostname.endswith("." + host) for host in NOT_A_MAKER):
        raise VehiclesError(f"{where}: {url.hostname} is not a maker's page")
    if url.hostname == "web.archive.org" and not text_or_none(entry.get("notes")):
        raise VehiclesError(f"{where}: an archived page needs notes")
    retrieved = entry.get("retrieved")
    if not isinstance(retrieved, dt.date) or isinstance(retrieved, dt.datetime):
        raise VehiclesError(f"{where}: retrieved must be a date")
    return retrieved


def _limited(value: Any, limit: float, name: str, where: str) -> float:
    number = number_or_none(value)
    if number is None or not 0 < number <= limit:
        raise VehiclesError(f"{where}: {name} must be a number above 0, at most {limit:g}")
    return number


DC_KW_MAX = 1000.0


def _chart(name: Any, value: Any, path: Path) -> Chart:
    where = f"{path}: chart {name}"
    entry = _mapping(value, where)
    _known(entry, CHART_KEYS, where)
    _provenance(entry, where)
    if not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256"))):
        raise VehiclesError(f"{where}: sha256 of the chart is required")
    peak = _limited(entry.get("dc_max_kw"), DC_KW_MAX, "dc_max_kw", where)
    raw = entry.get("points")
    pairs = raw if isinstance(raw, list) else []
    points = None
    if all(isinstance(p, list) and len(p) == 2 for p in pairs):
        points = parse_curve([{"soc": p[0], "kw": p[1]} for p in pairs], peak)
    if points is None:
        raise VehiclesError(f"{where}: points must be [SoC, kW] pairs up to dc_max_kw")
    usable = _limited(entry.get("usable_kwh"), USABLE_KWH_MAX, "usable_kwh", where)
    return Chart(name=str(name), usable_kwh=usable, dc_max_kw=peak, points=points)


def parse_charge_time(value: Any, where: str) -> ChargeTime | None:
    if value is None:
        return None
    entry = _mapping(value, f"{where}: charge_time")
    start, end = entry.get("from"), entry.get("to")
    minutes = number_or_none(entry.get("minutes"))
    if (
        set(entry) != {"from", "to", "minutes"}
        or not isinstance(start, int)
        or not isinstance(end, int)
        or not 0 <= start < end <= 100
        or minutes is None
        or minutes <= 0
    ):
        raise VehiclesError(f"{where}: charge_time needs from, to (SoC, whole) and minutes")
    return ChargeTime(from_soc=start, to_soc=end, minutes=minutes)


def _fields(entry: Mapping[Any, Any], where: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if "model" in entry:
        out["model"] = text_or_none(entry["model"])
        if out["model"] is None:
            raise VehiclesError(f"{where}: model is empty")
    if "variant" in entry:
        out["variant"] = text_or_none(entry["variant"])
    if "release_year" in entry:
        year = entry["release_year"]
        if not isinstance(year, int) or not YEAR_RANGE[0] <= year <= YEAR_RANGE[1]:
            raise VehiclesError(f"{where}: release_year out of range")
        out["release_year"] = year
    limits = (("usable_kwh", USABLE_KWH_MAX), ("obc_kw", OBC_KW_MAX), ("dc_max_kw", DC_KW_MAX))
    for name, limit in limits:
        if name == "dc_max_kw" and name in entry and entry[name] is None:
            out |= {"dc_max_kw": None, "dc_ports": (), "dc_curve": None}
            out["dc_curve_is_default"] = False
        elif name in entry:
            out[name] = _limited(entry[name], limit, name, where)
    return out


def _correction(entry: Mapping[Any, Any], charts: Mapping[str, Chart], where: str) -> Correction:
    _known(entry, CORRECTION_KEYS, where)
    retrieved = _provenance(entry, where)
    basis = entry.get("dc_curve_basis")
    if basis is not None and basis not in CURVE_BASES:
        raise VehiclesError(f"{where}: dc_curve_basis must be one of {', '.join(CURVE_BASES)}")
    for owner, key in BASIS_KEYS.items():
        if (basis == owner) != (entry.get(key) is not None):
            raise VehiclesError(f"{where}: {key} goes with dc_curve_basis: {owner}")
    time = parse_charge_time(entry.get("charge_time"), where)
    if "dc_max_kw" in entry and entry["dc_max_kw"] is None:
        if text_or_none(entry.get("notes")) is None:
            raise VehiclesError(f"{where}: no DC charging needs notes")
        if basis is not None or time is not None:
            raise VehiclesError(f"{where}: no DC charging, so no curve and no charge_time")
    if basis == "fitted" and time is None:
        raise VehiclesError(f"{where}: a fitted curve needs charge_time")
    chart = None
    if basis == "official":
        chart = charts.get(str(entry["chart"]))
        if chart is None:
            raise VehiclesError(f"{where}: no chart {entry['chart']}")
    return Correction(
        fields=_fields(entry, where),
        dc_curve_basis=cast(CurveBasis | None, basis),
        chart=chart,
        dc_curve_from=_uuid(entry["dc_curve_from"], where) if basis == "twin" else None,
        charge_time=time,
        retrieved=retrieved,
    )


def load_corrections(path: Path = DEFAULT_CORRECTIONS_PATH) -> Corrections:
    try:
        # A SafeLoader with one check added.
        raw = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)  # noqa: S506
    except VehiclesError as exc:
        raise VehiclesError(f"{path}: {exc}") from None
    doc = _mapping(raw or {}, str(path))
    _known(doc, frozenset({"charts", "corrections"}), str(path))
    charts = {
        str(name): _chart(name, value, path)
        for name, value in _mapping(doc.get("charts") or {}, f"{path}: charts").items()
    }
    changes: dict[uuid.UUID, Correction] = {}
    hidden: dict[uuid.UUID, uuid.UUID] = {}
    for key, value in _mapping(doc.get("corrections") or {}, f"{path}: corrections").items():
        vid = _uuid(key, str(path))
        where = f"{path}: {vid}"
        entry = _mapping(value, where)
        if vid in changes or vid in hidden:
            raise VehiclesError(f"{where} repeats")
        if "duplicate_of" in entry:
            if set(entry) != {"duplicate_of"}:
                raise VehiclesError(f"{where}: duplicate_of stands alone")
            hidden[vid] = _uuid(entry["duplicate_of"], where)
            if hidden[vid] == vid:
                raise VehiclesError(f"{where}: a duplicate of itself")
        else:
            changes[vid] = _correction(entry, charts, where)
    for vid, target in hidden.items():
        if target in hidden:
            raise VehiclesError(f"{path}: {vid} is a duplicate of {target}, itself hidden")
    return Corrections(changes=changes, hidden=hidden)


def _marked(row: VehicleRow, report: CorrectionReport) -> VehicleRow:
    """The row as the source gives it, its curve marked an estimate where it is one."""
    if row.dc_curve is None or row.dc_max_kw is None or row.dc_curve_is_default:
        return row
    if row.dc_max_kw == row.usable_kwh:
        report.battery_as_power += 1
    elif is_formula_curve(row.dc_curve, row.dc_max_kw):
        report.formula_curves += 1
    else:
        return row
    return replace(row, dc_curve_is_default=True)


def _corrected(
    source: VehicleRow, change: Correction, catalogue: Mapping[uuid.UUID, VehicleRow]
) -> VehicleRow:
    row = replace(source, **change.fields)
    where = f"correction of {source.id} ({source.label})"
    if change.dc_curve_basis is None:
        if row.dc_max_kw is not None and row.dc_max_kw != source.dc_max_kw:
            raise VehiclesError(f"{where}: a new dc_max_kw needs dc_curve_basis")
        return row
    if row.dc_max_kw is None:
        raise VehiclesError(f"{where}: a curve needs dc_max_kw")

    estimate = False
    curve: tuple[CurvePoint, ...]
    if change.chart is not None:
        chart = change.chart
        if (chart.usable_kwh, chart.dc_max_kw) != (row.usable_kwh, row.dc_max_kw):
            raise VehiclesError(
                f"{where}: chart {chart.name} is of {chart.usable_kwh:g} kWh and"
                f" {chart.dc_max_kw:g} kW, the car has {row.usable_kwh:g} and {row.dc_max_kw:g}"
            )
        curve = chart.points
    elif change.dc_curve_from is not None:
        twin = catalogue.get(change.dc_curve_from)
        if twin is None:
            raise VehiclesError(f"{where}: twin {change.dc_curve_from} is not in Open EV Data")
        if twin.dc_curve is None or twin.dc_max_kw != row.dc_max_kw:
            raise VehiclesError(
                f"{where}: twin {twin.id} has {twin.dc_max_kw} kW, not {row.dc_max_kw:g}"
            )
        curve, estimate = twin.dc_curve, twin.dc_curve_is_default
    elif change.dc_curve_basis == "fitted" and change.charge_time is not None:
        try:
            curve = fitted_curve(row.dc_max_kw, row.usable_kwh, change.charge_time)
        except VehiclesError as exc:
            raise VehiclesError(f"{where}: {exc}") from None
        estimate = True
    else:
        if source.dc_curve is None or source.dc_max_kw is None:
            raise VehiclesError(f"{where}: no curve to scale")
        curve = scaled_curve(source.dc_curve, source.dc_max_kw, row.dc_max_kw)
        estimate = True
    return replace(row, dc_curve=curve, dc_curve_is_default=estimate)


def apply_corrections(
    rows: Sequence[VehicleRow], corrections: Corrections
) -> tuple[list[VehicleRow], CorrectionReport]:
    """The rows to import: duplicates left out, corrections applied, estimates marked."""
    report = CorrectionReport()
    catalogue = {row.id: _marked(row, report) for row in rows}
    named = {*corrections.changes, *corrections.hidden, *corrections.hidden.values()}
    missing = sorted(str(vid) for vid in named - set(catalogue))
    if missing:
        raise VehiclesError(f"corrections: not in Open EV Data: {missing}")
    out: list[VehicleRow] = []
    for vid, row in catalogue.items():
        if vid in corrections.hidden:
            report.hidden += 1
            continue
        change = corrections.changes.get(vid)
        if change is None:
            out.append(row)
        else:
            out.append(_corrected(row, change, catalogue))
            report.corrected += 1
    return out, report
