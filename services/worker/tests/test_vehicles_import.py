"""Unit tests of ``vehicles_import``: the cleaning rules, the extra file and the pinned
download (httpx.MockTransport, no network, no database). The write is covered by
``test_vehicles_import_integration.py``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest

from ilektron_worker.vehicle_curves import charge_minutes
from ilektron_worker.vehicle_rows import CurvePoint, VehiclesError
from ilektron_worker.vehicles_import import (
    OPEN_EV_DATA_SHA256,
    OPEN_EV_DATA_URL,
    PIN,
    ImportReport,
    Skip,
    fetch_open_ev_data,
    load_extra_vehicles,
    normalize_vehicle,
    parse_open_ev_data,
)

REPO = Path(__file__).resolve().parents[3]
FIXTURE = Path(__file__).parent / "fixtures" / "open_ev_data" / "sample.json"
SAMPLE: dict[str, Any] = json.loads(FIXTURE.read_text("utf-8"))
URL = "https://example.invalid/ev-data.json"


def _fleet_ids() -> list[str]:
    """The ids the web's fleet asks for, read from ``fleet.ts`` itself."""
    src = (REPO / "apps" / "web" / "src" / "lib" / "fleet.ts").read_text("utf-8")
    block = src.split("export const FLEET = [", 1)[1].split("]", 1)[0]
    return re.findall(r'"([0-9a-f-]{36})"', block)


def _entry(**changes: Any) -> dict[str, Any]:
    """The fixture's first car (Tesla Model Y), with ``changes`` merged in."""
    raw = copy.deepcopy(SAMPLE["data"][0])
    raw.update(changes)
    return raw


def _normalize(raw: dict[str, Any]) -> tuple[Any, tuple[str, ...]]:
    return normalize_vehicle(raw, source_url=URL)


# --- normalize_vehicle --------------------------------------------------------------


def test_a_good_entry_becomes_a_row() -> None:
    row, nulled = _normalize(_entry())
    assert nulled == ()
    assert row.id == uuid.UUID(SAMPLE["data"][0]["id"])
    assert row.source == "open-ev-data"
    assert row.source_url == URL
    assert row.usable_kwh > 0
    assert row.dc_curve is not None
    assert [p.soc for p in row.dc_curve] == sorted(p.soc for p in row.dc_curve)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"vehicle_type": "motorbike"}, "not_a_car"),
        ({"vehicle_type": None}, "not_a_car"),
        ({"status": "pending"}, "pending_in_source"),
        ({"error": "empty model name"}, "pending_in_source"),
        ({"model": "  "}, "no_name"),
        ({"brand": None}, "no_name"),
        ({"id": "not-a-uuid"}, "bad_id"),
        ({"usable_battery_size": 0}, "battery_out_of_range"),
        ({"usable_battery_size": 251}, "battery_out_of_range"),
        ({"usable_battery_size": "75"}, "battery_out_of_range"),
        ({"energy_consumption": {"average_consumption": 81.1}}, "consumption_out_of_range"),
        ({"energy_consumption": {"average_consumption": 7.2}}, "consumption_out_of_range"),
        ({"energy_consumption": None}, "consumption_out_of_range"),
    ],
)
def test_an_entry_is_skipped_with_its_reason(changes: dict[str, Any], reason: str) -> None:
    with pytest.raises(Skip) as exc:
        _normalize(_entry(**changes))
    assert exc.value.reason == reason


def test_an_unknown_port_skips_the_entry() -> None:
    raw = _entry()
    raw["dc_charger"] = {**raw["dc_charger"], "ports": ["ccs", "gbt"]}
    with pytest.raises(Skip) as exc:
        _normalize(raw)
    assert exc.value.reason == "unknown_port"


def test_an_on_board_charger_above_22_kw_is_nulled() -> None:
    raw = _entry()
    raw["ac_charger"] = {**raw["ac_charger"], "max_power": 136}
    row, nulled = _normalize(raw)
    assert row.obc_kw is None
    assert nulled == ("obc_kw",)


def test_the_curve_is_sorted_by_soc() -> None:
    raw = _entry()
    points = [{"percentage": 50, "power": 100}, {"percentage": 0, "power": 80}]
    raw["dc_charger"] = {**raw["dc_charger"], "max_power": 150, "charging_curve": points}
    row, nulled = _normalize(raw)
    assert nulled == ()
    assert row.dc_curve == (CurvePoint(soc=0, kw=80), CurvePoint(soc=50, kw=100))


@pytest.mark.parametrize(
    "points",
    [
        [{"percentage": 10, "power": 100}],
        [{"percentage": 10, "power": 100}, {"percentage": 10, "power": 90}],
        [{"percentage": 10, "power": 100}, {"percentage": 120, "power": 90}],
        [{"percentage": 10, "power": 100}, {"percentage": 50, "power": 0}],
        [{"percentage": 10, "power": 100}, {"percentage": 50, "power": 300}],
        [{"percentage": 10, "power": 100}, "x"],
    ],
)
def test_a_curve_that_cannot_be_used_is_nulled(points: list[Any]) -> None:
    raw = _entry()
    raw["dc_charger"] = {**raw["dc_charger"], "max_power": 250, "charging_curve": points}
    row, nulled = _normalize(raw)
    assert row.dc_curve is None
    assert row.dc_curve_is_default is False
    assert nulled == ("dc_curve",)


def test_a_blank_variant_and_odd_fields_become_null() -> None:
    raw = _entry(variant="   ", release_year=1990)
    raw["ac_charger"] = {**raw["ac_charger"], "usable_phases": 4}
    row, _ = _normalize(raw)
    assert row.variant is None
    assert row.release_year is None
    assert row.ac_phases is None


# --- parse_open_ev_data on the fixture -----------------------------------------------


def test_every_fleet_vehicle_of_the_web_survives_the_cleaning() -> None:
    report = ImportReport()
    rows = parse_open_ev_data(FIXTURE.read_bytes(), report, source_url=URL)
    fleet = _fleet_ids()
    assert len(fleet) == 23
    assert {str(r.id) for r in rows} >= set(fleet)


def test_the_fixture_reports_each_rule_once() -> None:
    report = ImportReport()
    rows = parse_open_ev_data(FIXTURE.read_bytes(), report, source_url=URL)
    assert len(rows) == 24
    assert report.counts() == {
        "source_entries": 28,
        "imported": {},
        "deleted": 0,
        "skipped": {"consumption_out_of_range": 1, "not_a_car": 2, "pending_in_source": 1},
        "nulled": {"obc_kw": 1},
        "corrections": {
            "corrected": 0,
            "hidden": 0,
            "formula_curves": 0,
            "battery_as_power": 0,
        },
    }
    assert report.skipped["pending_in_source"] == ["Honda e"]
    assert report.nulled["obc_kw"] == ["BMW i5 xDrive40 Touring (2025)"]


def test_a_repeated_id_in_the_source_stops_the_parse() -> None:
    doc = {"data": [SAMPLE["data"][0], SAMPLE["data"][0]]}
    with pytest.raises(VehiclesError, match="repeats"):
        parse_open_ev_data(json.dumps(doc).encode(), ImportReport())


def test_a_body_without_a_data_array_is_an_error() -> None:
    with pytest.raises(VehiclesError, match="no data array"):
        parse_open_ev_data(b'{"meta": {}}', ImportReport())


# --- the extra file -------------------------------------------------------------------


def test_the_repo_extra_file_loads_and_cites_a_source_per_row() -> None:
    rows = load_extra_vehicles(REPO / "config" / "vehicles_extra.yaml")
    assert len(rows) == 12
    assert all(r.source == "extra" and r.source_url.startswith("https://") for r in rows)
    assert {r.brand for r in rows} == {"BYD", "Leapmotor", "Alfa Romeo", "Opel", "Toyota"}


def test_the_repo_extra_file_shares_no_id_with_the_fixture() -> None:
    extra = {r.id for r in load_extra_vehicles(REPO / "config" / "vehicles_extra.yaml")}
    assert extra.isdisjoint(uuid.UUID(e["id"]) for e in SAMPLE["data"])


GOOD_EXTRA = """\
vehicles:
  - id: 0f5c2b8e-3f27-4c8e-9a63-6b1c1f0d2a11
    brand: Test
    model: Car
    usable_kwh: 50
    consumption_kwh_100km: 16
    source_url: https://example.org/brochure.pdf
"""


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "vehicles_extra.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_a_minimal_extra_row_loads(tmp_path: Path) -> None:
    (row,) = load_extra_vehicles(_write(tmp_path, GOOD_EXTRA))
    assert row.label == "Test Car"
    assert row.ac_ports == () and row.dc_curve is None and row.obc_kw is None


def test_an_empty_extra_file_has_no_rows(tmp_path: Path) -> None:
    assert load_extra_vehicles(_write(tmp_path, "")) == []


TIME = "    charge_time: {from: 10, to: 80, minutes: 30}\n"


def test_an_extra_row_with_a_charge_time_gets_a_fitted_estimate(tmp_path: Path) -> None:
    body = GOOD_EXTRA.replace("    brand: Test\n", "    brand: Test\n    dc_max_kw: 100\n" + TIME)
    (row,) = load_extra_vehicles(_write(tmp_path, body))
    assert row.dc_curve is not None and row.dc_curve_is_default
    assert max(p.kw for p in row.dc_curve) == 100
    assert charge_minutes(row.dc_curve, 50, 10, 80) == pytest.approx(30, abs=0.5)


def test_every_repo_extra_row_charges_on_a_marked_estimate() -> None:
    rows = load_extra_vehicles(REPO / "config" / "vehicles_extra.yaml")
    assert all(r.dc_curve is not None and r.dc_curve_is_default for r in rows)


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (("    source_url: https://example.org/brochure.pdf\n", ""), "source_url is required"),
        (("https://example.org", "http://example.org"), "https URL"),
        (("0f5c2b8e-3f27-4c8e-9a63-6b1c1f0d2a11", "nope"), "not a UUID"),
        (("    brand: Test\n", "    brand: Test\n    colour: red\n"), "unknown keys"),
        (("usable_kwh: 50", "usable_kwh: 300"), "usable_kwh above"),
        (("usable_kwh: 50", "usable_kwh: -1"), "positive number"),
        (("consumption_kwh_100km: 16", "consumption_kwh_100km: 45"), "outside"),
        (("    model: Car\n", ""), "brand and model"),
        (("    brand: Test\n", "    brand: Test\n    obc_kw: 43\n"), "obc_kw above"),
        (("    brand: Test\n", "    brand: Test\n    ac_phases: 4\n"), "ac_phases"),
        (("    brand: Test\n", "    brand: Test\n    dc_ports: [gbt]\n"), "unknown port"),
        (("    brand: Test\n", "    brand: Test\n    release_year: 1990\n"), "release_year"),
        (
            ("    brand: Test\n", "    brand: Test\n    dc_curve: [{soc: 10, kw: 50}]\n"),
            "dc_curve",
        ),
        (("    brand: Test\n", "    brand: Test\n" + TIME), "charge_time needs dc_max_kw"),
        (
            (
                "    brand: Test\n",
                "    brand: Test\n    dc_max_kw: 100\n" + TIME.replace("10,", "1.5,"),
            ),
            "charge_time needs from",
        ),
        (
            (
                "    brand: Test\n",
                "    brand: Test\n    dc_max_kw: 100\n" + TIME.replace("30}", "5}"),
            ),
            "more than the 5 given",
        ),
        (
            (
                "    brand: Test\n",
                "    brand: Test\n    dc_max_kw: 100\n"
                + TIME
                + "    dc_curve: [{soc: 0, kw: 100}, {soc: 100, kw: 20}]\n",
            ),
            "dc_curve or charge_time",
        ),
    ],
)
def test_a_bad_extra_row_stops_the_load(
    tmp_path: Path, edit: tuple[str, str], message: str
) -> None:
    body = GOOD_EXTRA.replace(*edit)
    assert body != GOOD_EXTRA
    with pytest.raises(VehiclesError, match=message):
        load_extra_vehicles(_write(tmp_path, body))


def test_a_repeated_extra_id_stops_the_load(tmp_path: Path) -> None:
    row = GOOD_EXTRA.split("vehicles:\n", 1)[1]
    with pytest.raises(VehiclesError, match="id repeats"):
        load_extra_vehicles(_write(tmp_path, GOOD_EXTRA + row))


# --- the pinned download --------------------------------------------------------------


def test_the_url_is_the_pinned_commit() -> None:
    assert f"/{PIN}/data/ev-data.json" in OPEN_EV_DATA_URL
    assert len(OPEN_EV_DATA_SHA256) == 64


async def _fetch(response: httpx.Response, sha256: str) -> bytes:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return response

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        body = await fetch_open_ev_data(client, url=URL, sha256=sha256)
    assert seen[0].headers["user-agent"].startswith("IlektronVehicles/")
    return body


async def test_a_body_with_the_pinned_digest_is_returned() -> None:
    body = b'{"data": []}'
    assert await _fetch(httpx.Response(200, content=body), hashlib.sha256(body).hexdigest()) == body


async def test_a_body_with_another_digest_is_an_error() -> None:
    with pytest.raises(VehiclesError, match="sha256"):
        await _fetch(httpx.Response(200, content=b'{"data": []}'), "0" * 64)


async def test_a_non_200_is_an_error() -> None:
    with pytest.raises(VehiclesError, match="HTTP 404"):
        await _fetch(httpx.Response(404), "0" * 64)
