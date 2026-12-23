"""``config/vehicles_corrections.yaml``: the strict loader, and what applying it does to
the catalogue (ADR 0023). The repo's own file is applied to the whole pinned Open EV Data
file, kept compressed next to its sample.
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import re
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from ilektron_worker.vehicle_corrections import (
    Corrections,
    apply_corrections,
    load_corrections,
)
from ilektron_worker.vehicle_curves import charge_minutes
from ilektron_worker.vehicle_rows import CurvePoint, VehicleRow, VehiclesError
from ilektron_worker.vehicles_import import OPEN_EV_DATA_SHA256, ImportReport, parse_open_ev_data

REPO = Path(__file__).resolve().parents[3]
REPO_FILE = REPO / "config" / "vehicles_corrections.yaml"
PINNED = Path(__file__).parent / "fixtures" / "open_ev_data" / "ev-data.json.gz"

KEPT = uuid.UUID("11111111-1111-4111-8111-111111111111")
COPY = uuid.UUID("22222222-2222-4222-8222-222222222222")
TWIN = uuid.UUID("33333333-3333-4333-8333-333333333333")

HEAD = f"""\
corrections:
  {KEPT}:
    source_url: https://maker.example/data.pdf
    retrieved: 2026-12-24
"""
CHART = """\
charts:
  sister:
    source_url: https://maker.example/chart
    sha256: "{sha}"
    retrieved: 2026-12-24
    usable_kwh: 50
    dc_max_kw: 100
    points: [[10, 90], [50, 100], [100, 20]]
""".format(sha="a" * 64)


def _row(
    vid: uuid.UUID = KEPT,
    *,
    usable: float = 50.0,
    dc_max: float | None = 50.0,
    points: tuple[tuple[float, float], ...] = ((0, 50), (30, 45), (100, 5)),
    default: bool = False,
) -> VehicleRow:
    return VehicleRow(
        id=vid,
        brand="Test",
        model="gt",
        variant="quattro",
        release_year=2021,
        usable_kwh=usable,
        consumption_kwh_100km=16.0,
        obc_kw=11.0,
        ac_phases=3,
        ac_ports=("type2",),
        dc_max_kw=dc_max,
        dc_ports=("ccs",),
        dc_curve=tuple(CurvePoint(soc=s, kw=k) for s, k in points),
        dc_curve_is_default=default,
        source="open-ev-data",
        source_url="https://example.invalid/ev-data.json",
    )


def _load(tmp_path: Path, body: str) -> Corrections:
    path = tmp_path / "vehicles_corrections.yaml"
    path.write_text(body, encoding="utf-8")
    return load_corrections(path)


def _apply_one(tmp_path: Path, body: str, *others: VehicleRow, **row: object) -> VehicleRow:
    rows, _ = apply_corrections(
        [_row(**row), *others],  # type: ignore[arg-type]
        _load(tmp_path, body),
    )
    return next(r for r in rows if r.id == KEPT)


# --- what a correction does -----------------------------------------------------------


def test_a_corrected_name_keeps_the_rest_of_the_row(tmp_path: Path) -> None:
    row = _apply_one(tmp_path, HEAD + "    model: e-tron GT quattro\n    variant: null\n")
    assert (row.model, row.variant) == ("e-tron GT quattro", None)
    assert row.usable_kwh == 50 and row.dc_curve == _row().dc_curve


def test_a_field_left_out_is_not_touched(tmp_path: Path) -> None:
    row = _apply_one(tmp_path, HEAD + "    model: e-tron GT\n")
    assert row.variant == "quattro"


def test_an_official_chart_is_the_models_own_curve(tmp_path: Path) -> None:
    body = CHART + HEAD + "    dc_max_kw: 100\n    dc_curve_basis: official\n    chart: sister\n"
    row = _apply_one(tmp_path, body, default=True)
    assert row.dc_max_kw == 100
    assert row.dc_curve == (CurvePoint(10, 90), CurvePoint(50, 100), CurvePoint(100, 20))
    assert row.dc_curve_is_default is False


def test_a_fitted_curve_is_an_estimate_with_the_official_time(tmp_path: Path) -> None:
    row = _apply_one(
        tmp_path,
        HEAD
        + "    dc_max_kw: 100\n    dc_curve_basis: fitted\n"
        + "    charge_time: {from: 10, to: 80, minutes: 25}\n",
    )
    assert row.dc_curve is not None
    assert charge_minutes(row.dc_curve, row.usable_kwh, 10, 80) == pytest.approx(25, abs=0.1)
    assert row.dc_curve_is_default is True


def test_a_scaled_curve_is_an_estimate(tmp_path: Path) -> None:
    row = _apply_one(tmp_path, HEAD + "    dc_max_kw: 100\n    dc_curve_basis: scaled\n")
    assert row.dc_curve == (CurvePoint(0, 100), CurvePoint(30, 90), CurvePoint(100, 10))
    assert row.dc_curve_is_default is True


@pytest.mark.parametrize("default", [True, False])
def test_a_twins_curve_brings_its_own_mark(tmp_path: Path, default: bool) -> None:
    twin = _row(TWIN, dc_max=100, points=((0, 100), (45, 97), (100, 12)), default=default)
    body = HEAD + f"    dc_max_kw: 100\n    dc_curve_basis: twin\n    dc_curve_from: {TWIN}\n"
    row = _apply_one(tmp_path, body, twin)
    assert row.dc_curve == twin.dc_curve
    assert row.dc_curve_is_default is default


def test_a_twin_with_another_maximum_is_refused(tmp_path: Path) -> None:
    twin = _row(TWIN, dc_max=155, points=((0, 155), (100, 12)))
    body = HEAD + f"    dc_max_kw: 100\n    dc_curve_basis: twin\n    dc_curve_from: {TWIN}\n"
    with pytest.raises(VehiclesError, match="155"):
        _apply_one(tmp_path, body, twin)


def test_a_car_without_dc_charging_loses_its_dc_figures(tmp_path: Path) -> None:
    row = _apply_one(tmp_path, HEAD + "    dc_max_kw: null\n    notes: AC only\n")
    assert (row.dc_max_kw, row.dc_ports, row.dc_curve) == (None, (), None)
    assert not row.dc_curve_is_default and row.ac_ports == ("type2",)


def test_a_duplicate_is_left_out_and_counted(tmp_path: Path) -> None:
    corrections = _load(tmp_path, HEAD + f"  {COPY}:\n    duplicate_of: {KEPT}\n")
    rows, report = apply_corrections([_row(), _row(COPY)], corrections)
    assert [r.id for r in rows] == [KEPT]
    assert (report.corrected, report.hidden) == (1, 1)


def test_the_twin_of_a_correction_may_itself_be_hidden(tmp_path: Path) -> None:
    twin = _row(TWIN, dc_max=100, points=((0, 100), (45, 97), (100, 12)))
    body = (
        HEAD
        + f"    dc_max_kw: 100\n    dc_curve_basis: twin\n    dc_curve_from: {TWIN}\n"
        + f"  {TWIN}:\n    duplicate_of: {KEPT}\n"
    )
    assert _apply_one(tmp_path, body, twin).dc_curve == twin.dc_curve


# --- what the source's own rows say of themselves ---------------------------------------


def test_a_formula_curve_of_the_source_is_marked_an_estimate(tmp_path: Path) -> None:
    formula = _row(TWIN, dc_max=100, points=((0, 100), (50, 100), (80, 60), (100, 30)))
    (row,), report = apply_corrections([formula], _load(tmp_path, ""))
    assert row.dc_curve_is_default is True
    assert row.dc_curve == formula.dc_curve
    assert (report.formula_curves, report.battery_as_power) == (1, 0)


def test_a_row_with_the_battery_as_power_is_marked_until_corrected(tmp_path: Path) -> None:
    (row,), report = apply_corrections([_row()], _load(tmp_path, ""))
    assert row.dc_curve_is_default is True
    assert (report.formula_curves, report.battery_as_power) == (0, 1)


def test_a_measured_curve_is_not_marked(tmp_path: Path) -> None:
    measured = _row(TWIN, dc_max=100, points=((0, 80), (37, 100), (100, 12)))
    (row,), _ = apply_corrections([measured], _load(tmp_path, ""))
    assert row == measured


# --- the strict loader ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("corrections: [1]\n", "corrections must be a mapping"),
        ("rows: {}\n", "unknown keys"),
        ("corrections:\n  nope:\n    duplicate_of: x\n", "not a UUID"),
        (HEAD.replace("    source_url: https://maker.example/data.pdf\n", ""), "source_url"),
        (HEAD.replace("https:", "http:"), "https URL"),
        (HEAD.replace("maker.example", "ev-database.org"), "not a maker's page"),
        (HEAD.replace("maker.example", "www.fastnedcharging.com"), "not a maker's page"),
        (HEAD.replace("    retrieved: 2026-12-24\n", ""), "retrieved"),
        (HEAD.replace("2026-12-24", "yesterday"), "retrieved"),
        (HEAD.replace("https://", "https://web.archive.org/web/2022/https://"), "notes"),
        (HEAD + "    colour: red\n", "unknown keys"),
        (HEAD + "    model: ''\n", "model"),
        (HEAD + "    usable_kwh: 300\n", "usable_kwh"),
        (HEAD + "    obc_kw: 43\n", "obc_kw"),
        (HEAD + "    dc_max_kw: -1\n", "dc_max_kw"),
        (HEAD + "    dc_max_kw: null\n", "no DC charging needs notes"),
        (
            HEAD + "    dc_max_kw: null\n    notes: AC\n    dc_curve_basis: scaled\n",
            "no DC charging",
        ),
        (
            HEAD + "    dc_max_kw: null\n    notes: AC\n"
            "    charge_time: {from: 10, to: 80, minutes: 40}\n",
            "no DC charging",
        ),
        (HEAD + "    release_year: 1990\n", "release_year"),
        (HEAD + "    dc_curve_basis: guess\n", "dc_curve_basis"),
        (HEAD + "    dc_curve_basis: official\n", "chart"),
        (HEAD + "    dc_curve_basis: official\n    chart: none\n", "no chart"),
        (HEAD + "    dc_curve_basis: twin\n", "dc_curve_from"),
        (HEAD + "    dc_curve_basis: fitted\n", "charge_time"),
        (HEAD + "    chart: sister\n", "chart"),
        (HEAD + "    charge_time: {from: 80, to: 10, minutes: 30}\n", "charge_time"),
        (HEAD + "    charge_time: {from: 10, to: 80}\n", "charge_time"),
        (
            HEAD + f"  {COPY}:\n    duplicate_of: {KEPT}\n    model: X\n",
            "duplicate_of stands alone",
        ),
        (HEAD + f"  {COPY}:\n    duplicate_of: {COPY}\n", "itself"),
        (
            HEAD + f"  {COPY}:\n    duplicate_of: {TWIN}\n  {TWIN}:\n    duplicate_of: {KEPT}\n",
            "itself hidden",
        ),
        (HEAD + HEAD.split("\n", 1)[1], "repeats"),
        (CHART.replace("a" * 64, "abc"), "sha256"),
        (CHART.replace("[50, 100]", "[50, 120]"), "points"),
    ],
)
def test_a_bad_file_stops_the_load(tmp_path: Path, body: str, message: str) -> None:
    with pytest.raises(VehiclesError, match=message):
        _load(tmp_path, body)


def test_an_empty_file_corrects_nothing(tmp_path: Path) -> None:
    corrections = _load(tmp_path, "")
    assert not corrections.changes and not corrections.hidden


# --- the file against the catalogue ------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (HEAD.replace(str(KEPT), str(TWIN)), "not in Open EV Data"),
        (HEAD + f"  {TWIN}:\n    duplicate_of: {KEPT}\n", "not in Open EV Data"),
        (HEAD + f"  {COPY}:\n    duplicate_of: {TWIN}\n", "not in Open EV Data"),
        (HEAD + "    dc_max_kw: 100\n", "dc_curve_basis"),
        (
            CHART
            + HEAD
            + "    usable_kwh: 51\n    dc_max_kw: 100\n    dc_curve_basis: official\n"
            + "    chart: sister\n",
            "50 kWh",
        ),
        (CHART + HEAD + "    dc_curve_basis: official\n    chart: sister\n", "100 kW"),
        (
            HEAD + f"    dc_curve_basis: twin\n    dc_curve_from: {TWIN}\n",
            "not in Open EV Data",
        ),
    ],
)
def test_a_correction_that_does_not_fit_the_catalogue_stops_the_import(
    tmp_path: Path, body: str, message: str
) -> None:
    with pytest.raises(VehiclesError, match=message):
        apply_corrections([_row(), _row(COPY)], _load(tmp_path, body))


# --- the repo's file on the whole pinned catalogue ------------------------------------------


@pytest.fixture(scope="module")
def catalogue() -> list[VehicleRow]:
    body = gzip.decompress(PINNED.read_bytes())
    assert hashlib.sha256(body).hexdigest() == OPEN_EV_DATA_SHA256
    return parse_open_ev_data(body, ImportReport())


def test_the_repo_file_applies_to_the_pinned_catalogue(catalogue: list[VehicleRow]) -> None:
    corrections = load_corrections(REPO_FILE)
    rows, report = apply_corrections(catalogue, corrections)
    assert report.corrected == len(corrections.changes) > 0
    assert report.hidden == len(corrections.hidden) == len(catalogue) - len(rows)


def test_every_repo_correction_was_read_on_a_date_that_has_passed() -> None:
    today = dt.datetime.now(ZoneInfo("Europe/Athens")).date()  # the dates are written in Greece
    corrections = load_corrections(REPO_FILE)
    assert all(c.retrieved <= today for c in corrections.changes.values())


def test_every_fleet_vehicle_stays_and_charges_on_dc() -> None:
    src = (REPO / "apps" / "web" / "src" / "lib" / "fleet.ts").read_text("utf-8")
    block = src.split("export const FLEET = [", 1)[1].split("]", 1)[0]
    fleet = {uuid.UUID(i) for i in re.findall(r'"([0-9a-f-]{36})"', block)}
    assert len(fleet) == 23
    corrections = load_corrections(REPO_FILE)
    assert fleet.isdisjoint(corrections.hidden)
    ac_only = {v for v, c in corrections.changes.items() if c.fields.get("dc_max_kw", 1) is None}
    assert ac_only and fleet.isdisjoint(ac_only)


def test_every_corrected_curve_is_near_the_makers_time(catalogue: list[VehicleRow]) -> None:
    """The sum leaves out charging losses, so an official chart may come out a little
    faster than the maker says; more than 15 % off means a wrong chart or a wrong figure."""
    corrections = load_corrections(REPO_FILE)
    rows = {r.id: r for r in apply_corrections(catalogue, corrections)[0]}
    checked = 0
    for vid, change in corrections.changes.items():
        time, row = change.charge_time, rows[vid]
        if time is None or change.dc_curve_basis is None or row.dc_curve is None:
            continue
        got = charge_minutes(row.dc_curve, row.usable_kwh, time.from_soc, time.to_soc)
        assert got == pytest.approx(time.minutes, rel=0.15), row.label
        checked += 1
    assert checked > 0


def test_the_291_formula_curves_of_the_source_are_marked(
    tmp_path: Path, catalogue: list[VehicleRow]
) -> None:
    rows, report = apply_corrections(catalogue, _load(tmp_path, ""))
    assert (report.formula_curves, report.battery_as_power) == (291, 426)
    assert sum(r.dc_curve_is_default for r in rows) == 395 + 291 + 426
