"""Contract tests of the OCPI parser on cut real MYFAH files (tests/fixtures/myfah)."""

from __future__ import annotations

import io
import json
import zipfile
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from ilektron_worker.ocpi.models import (
    DynamicLocation,
    EvseStatus,
    PriceComponentType,
    StaticLocation,
    Tariff,
)
from ilektron_worker.ocpi.parse import (
    MAX_UNZIPPED_BYTES,
    FeedError,
    parse_dynamic,
    parse_static,
    read_payload,
)

FIXTURES = Path(__file__).parent / "fixtures" / "myfah"
STATIC_BYTES = (FIXTURES / "static.json").read_bytes()
DYNAMIC_BYTES = (FIXTURES / "dynamic.json").read_bytes()
BOM = b"\xef\xbb\xbf"


def _raw(kind: str) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((FIXTURES / f"{kind}.json").read_text("utf-8-sig"))
    return doc


def _encode(doc: dict[str, Any]) -> bytes:
    return BOM + json.dumps(doc, ensure_ascii=False).encode()


def _zip(payload: bytes, name: str = "GR.IDRO.static.data.latest.json") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, payload)
    return buf.getvalue()


@pytest.fixture(scope="module")
def static() -> dict[str, StaticLocation]:
    feed = parse_static(STATIC_BYTES)
    assert feed.errors == []
    return {loc.id: loc for loc in feed.locations}


@pytest.fixture(scope="module")
def dynamic() -> dict[str, DynamicLocation]:
    feed = parse_dynamic(DYNAMIC_BYTES)
    assert feed.errors == []
    return {loc.id: loc for loc in feed.locations}


def _tariffs(loc: DynamicLocation) -> list[Tariff]:
    return [t for e in loc.evses for c in e.connectors for t in c.tariffs]


# --- the file as a whole --------------------------------------------------------------


def test_fixtures_keep_the_source_bom() -> None:
    assert STATIC_BYTES.startswith(BOM)
    assert DYNAMIC_BYTES.startswith(BOM)


def test_plain_utf8_decoding_fails_on_the_bom() -> None:
    # Why read_payload uses utf-8-sig: the registry's BOM breaks a plain utf-8 json.loads.
    with pytest.raises(json.JSONDecodeError):
        json.loads(STATIC_BYTES.decode("utf-8"))


def test_static_counts_match_the_raw_file() -> None:
    raw = _raw("static")["Locations"]
    feed = parse_static(STATIC_BYTES)
    assert feed.kind == "static"
    assert feed.received == len(raw) == 17
    assert sum(len(loc.evses) for loc in feed.locations) == sum(len(r["evses"]) for r in raw)
    assert sum(len(e.connectors) for loc in feed.locations for e in loc.evses) == sum(
        len(e["connectors"]) for r in raw for e in r["evses"]
    )


def test_dynamic_counts_match_the_raw_file() -> None:
    raw = _raw("dynamic")["Locations"]
    feed = parse_dynamic(DYNAMIC_BYTES)
    assert feed.received == len(raw) == 17
    tariffs = sum(
        len(c.get("_openapiTariffs", [])) for r in raw for e in r["evses"] for c in e["connectors"]
    )
    assert sum(len(_tariffs(loc)) for loc in feed.locations) == tariffs


def test_bom_is_optional() -> None:
    without = STATIC_BYTES.removeprefix(BOM)
    assert len(parse_static(without).locations) == len(parse_static(STATIC_BYTES).locations)


def test_zip_payload_reads_like_the_bare_json() -> None:
    assert read_payload(_zip(STATIC_BYTES)) == read_payload(STATIC_BYTES)
    assert len(parse_static(_zip(STATIC_BYTES)).locations) == 17


@pytest.mark.parametrize("cut", [1, 100, len(STATIC_BYTES) // 2, len(STATIC_BYTES) - 3])
def test_cut_file_is_rejected(cut: int) -> None:
    # A cut can land inside the BOM or a Greek character, so "not UTF-8" also counts.
    with pytest.raises(FeedError, match=r"invalid JSON|top level|not UTF-8"):
        parse_static(STATIC_BYTES[:cut])


def test_cut_zip_is_rejected() -> None:
    data = _zip(STATIC_BYTES)
    with pytest.raises(FeedError, match="bad zip"):
        parse_static(data[: len(data) // 2])


def test_zip_with_two_members_is_rejected() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("a.json", "{}")
        zf.writestr("b.json", "{}")
    with pytest.raises(FeedError, match=r"one \.json"):
        read_payload(buf.getvalue())


def test_oversized_zip_member_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ilektron_worker.ocpi.parse.MAX_UNZIPPED_BYTES", 1024)
    assert MAX_UNZIPPED_BYTES > 1024
    with pytest.raises(FeedError, match="over the limit"):
        read_payload(_zip(STATIC_BYTES))


def test_source_status_other_than_ok_is_rejected() -> None:
    doc = _raw("static")
    doc["status"], doc["statusDesc"] = "error", "maintenance"
    with pytest.raises(FeedError, match="'error'"):
        parse_static(_encode(doc))


def test_missing_locations_is_rejected() -> None:
    with pytest.raises(FeedError, match="no Locations"):
        parse_static(_encode({"status": "ok", "statusDesc": "success"}))


def test_not_utf8_is_rejected() -> None:
    with pytest.raises(FeedError, match="not UTF-8"):
        read_payload(b'{"status": "\xff"}')


# --- one bad record does not sink the file ---------------------------------------------


def test_bad_record_is_reported_and_the_rest_kept() -> None:
    doc = _raw("static")
    doc["Locations"][0]["evses"][0]["status"] = "ON_FIRE"
    doc["Locations"][1]["coordinates"]["latitude"] = "137.9"
    feed = parse_static(_encode(doc))
    assert len(feed.locations) == 15
    assert feed.received == 17
    assert [e.location_id for e in feed.errors] == [
        doc["Locations"][0]["id"],
        doc["Locations"][1]["id"],
    ]
    assert any("status" in m for m in feed.errors[0].messages)
    assert any("latitude" in m for m in feed.errors[1].messages)
    # Input values stay out of the error text that goes to logs and sync_runs.
    assert not any("ON_FIRE" in m or "137.9" in m for e in feed.errors for m in e.messages)


def test_repeated_location_id_keeps_the_first() -> None:
    doc = _raw("static")
    first = doc["Locations"][0]
    doc["Locations"].append(first)
    feed = parse_static(_encode(doc))
    assert len(feed.locations) == 17
    assert feed.errors[0].location_id == first["id"]
    assert feed.errors[0].messages == ("id repeats in the file",)


def test_repeated_uid_inside_one_location_is_an_error() -> None:
    doc = _raw("static")
    loc = doc["Locations"][0]
    loc["evses"].append(loc["evses"][0])
    feed = parse_static(_encode(doc))
    assert feed.errors[0].location_id == loc["id"]
    assert any("repeats" in m for m in feed.errors[0].messages)


# --- timestamps -------------------------------------------------------------------------


def test_naive_timestamps_are_read_as_utc(static: dict[str, StaticLocation]) -> None:
    # Raw "2026-12-17T02:29:49": the registry writes UTC without a zone (plan §1.1).
    loc = static["GR-PPC-Scs32622-L"]
    assert loc.last_updated == datetime(2026, 12, 17, 2, 29, 49, tzinfo=UTC)
    assert loc.last_updated.utcoffset() is not None


def test_fractional_timestamps_parse(dynamic: dict[str, DynamicLocation]) -> None:
    raw = {
        e["uid"]: e["last_updated"]
        for e in next(r for r in _raw("dynamic")["Locations"] if r["id"] == "GR-NRG-S5")["evses"]
    }
    assert any("." in v for v in raw.values())
    for evse in dynamic["GR-NRG-S5"].evses:
        assert evse.last_updated.tzinfo is UTC
        assert evse.last_updated.isoformat().startswith(raw[evse.uid][:19])


def test_timestamps_with_an_offset_are_converted_to_utc() -> None:
    doc = _raw("dynamic")
    doc["Locations"][0]["last_updated"] = "2026-12-17T13:00:00+02:00"
    loc = parse_dynamic(_encode(doc)).locations[0]
    assert loc.last_updated == datetime(2026, 12, 17, 11, 0, tzinfo=UTC)


# --- locations, EVSEs, connectors -------------------------------------------------------


def test_static_location_fields(static: dict[str, StaticLocation]) -> None:
    loc = static["GR-PPC-Scs32622-L"]
    assert loc.publish is True
    assert loc.party_id == "PPC"
    assert loc.coordinates.latitude == Decimal("37.83628")
    assert loc.coordinates.longitude == Decimal("23.766972")
    assert loc.opening_times is not None and loc.opening_times.twentyfourseven
    assert loc.operator is not None and loc.operator.name == "DEI Blue"
    assert [e.status for e in loc.evses] == [
        EvseStatus.UNKNOWN,
        EvseStatus.AVAILABLE,
        EvseStatus.OUTOFORDER,
        EvseStatus.AVAILABLE,
    ]
    connector = loc.evses[0].connectors[0]
    assert (connector.standard, connector.max_electric_power) == ("IEC_62196_T2", 22000)


def test_unpublished_location_with_opening_hours(static: dict[str, StaticLocation]) -> None:
    loc = static["GR-PPC-Scs32624-L"]
    assert loc.publish is False
    assert loc.opening_times is not None
    assert loc.opening_times.regular_hours
    assert all(1 <= h.weekday <= 7 for h in loc.opening_times.regular_hours)


def test_missing_operator_and_power_stay_missing(static: dict[str, StaticLocation]) -> None:
    assert static["GR-FRZ-S157889"].operator is None
    powers = [
        c.max_electric_power for e in static["GR-EVZ-Sveefil-62200316"].evses for c in e.connectors
    ]
    assert None in powers


def test_suboperator_and_operator_logo(static: dict[str, StaticLocation]) -> None:
    loc = static["GR-NRG-S5"]
    assert loc.suboperator is not None and loc.suboperator.name == "nrg"
    assert loc.operator is not None and loc.operator.logo is not None
    assert loc.operator.logo.url.startswith("http")


def test_uid_may_repeat_across_locations(static: dict[str, StaticLocation]) -> None:
    a = {e.uid for e in static["GR-PPC-Scs32624-L"].evses}
    b = {e.uid for e in static["GR-PPC-Scs42741-L"].evses}
    assert a & b


def test_dc_connectors(static: dict[str, StaticLocation]) -> None:
    standards = {c.standard for e in static["GR-PPC-Scs32649-L"].evses for c in e.connectors}
    assert {"CHADEMO", "IEC_62196_T2_COMBO"} <= standards


def test_statuses_in_the_dynamic_fixture(dynamic: dict[str, DynamicLocation]) -> None:
    statuses = Counter(e.status for loc in dynamic.values() for e in loc.evses)
    assert statuses[EvseStatus.RESERVED] >= 1
    assert EvseStatus.RESERVED in {e.status for e in dynamic["GR-PPC-Scs32667-L"].evses}


def test_files_disagree_on_membership(
    static: dict[str, StaticLocation], dynamic: dict[str, DynamicLocation]
) -> None:
    # The two files are cut at different times; the swap (Φ1-T2) has to handle both cases.
    assert "GR-PPC-Scs43238-L" in static and "GR-PPC-Scs43238-L" not in dynamic
    assert "GR-PPC-Scs43245-L" in dynamic and "GR-PPC-Scs43245-L" not in static


# --- tariffs ----------------------------------------------------------------------------


def test_price_is_an_exact_decimal(dynamic: dict[str, DynamicLocation]) -> None:
    component = _tariffs(dynamic["GR-PPC-Scs32622-L"])[0].elements[0].price_components[0]
    assert component.type is PriceComponentType.ENERGY
    assert component.price == Decimal("0.4245")
    assert component.vat == Decimal(6)
    assert component.step_size == 1


def test_vat_written_as_6_0_reads_as_6(dynamic: dict[str, DynamicLocation]) -> None:
    raw = json.dumps(next(r for r in _raw("dynamic")["Locations"] if r["id"] == "GR-HEC-SR140"))
    assert '"vat": "6.0"' in raw
    vats = {
        p.vat
        for t in _tariffs(dynamic["GR-HEC-SR140"])
        for el in t.elements
        for p in el.price_components
    }
    assert Decimal(6) in vats
    assert all(v is None or str(v) == "6" for v in vats if v == 6)


def test_missing_vat_is_not_declared(dynamic: dict[str, DynamicLocation]) -> None:
    components = [
        p
        for t in _tariffs(dynamic["GR-PPC-Scs32679-L"])
        for el in t.elements
        for p in el.price_components
    ]
    undeclared = [p for p in components if not p.vat_declared]
    assert undeclared and all(p.vat is None for p in undeclared)


def test_island_vat_4(dynamic: dict[str, DynamicLocation]) -> None:
    vats = {
        p.vat
        for t in _tariffs(dynamic["GR-PPC-Scs32660-L"])
        for el in t.elements
        for p in el.price_components
    }
    assert Decimal(4) in vats


def test_24_percent_on_energy_is_kept_as_sent(dynamic: dict[str, DynamicLocation]) -> None:
    connector_tariffs = [len(c.tariffs) for e in dynamic["GR-ZAP-S1"].evses for c in e.connectors]
    assert max(connector_tariffs) == 3
    energy = [
        p
        for t in _tariffs(dynamic["GR-ZAP-S1"])
        for el in t.elements
        for p in el.price_components
        if p.type is PriceComponentType.ENERGY
    ]
    assert any(p.vat == Decimal(24) for p in energy)


def test_default_tariff_type_is_kept_and_flagged(dynamic: dict[str, DynamicLocation]) -> None:
    types = {t.type: t.is_standard_type for t in _tariffs(dynamic["GR-PPC-Scs32679-L"])}
    assert types.get("DEFAULT") is False
    assert types.get("AD_HOC_PAYMENT") is True


def test_step_size_zero_and_missing_are_kept(dynamic: dict[str, DynamicLocation]) -> None:
    flat = [
        p
        for t in _tariffs(dynamic["GR-EMU-S3267215084545057262019699-L"])
        for el in t.elements
        for p in el.price_components
        if p.type is PriceComponentType.FLAT
    ]
    assert any(p.step_size == 0 for p in flat)
    steps = {
        p.step_size
        for t in _tariffs(dynamic["GR-NRG-S5"])
        for el in t.elements
        for p in el.price_components
    }
    assert None in steps


def test_two_elements_and_no_tariffs(dynamic: dict[str, DynamicLocation]) -> None:
    assert any(len(t.elements) == 2 for t in _tariffs(dynamic["GR-EVR-S6"]))
    assert _tariffs(dynamic["GR-NRG-S27"]) == []


def test_dei_blue_two_tariffs_on_one_connector(dynamic: dict[str, DynamicLocation]) -> None:
    pairs = [
        c.tariffs
        for e in dynamic["GR-PPC-Scs32640-L"].evses
        for c in e.connectors
        if len(c.tariffs) == 2
    ]
    assert pairs
    first, second = pairs[0]
    assert first.content_hash != second.content_hash


def test_raw_tariff_is_kept_verbatim(dynamic: dict[str, DynamicLocation]) -> None:
    raw = next(r for r in _raw("dynamic")["Locations"] if r["id"] == "GR-HEC-SR140")
    raw_tariffs = [
        t for e in raw["evses"] for c in e["connectors"] for t in c.get("_openapiTariffs", [])
    ]
    assert [t.raw for t in _tariffs(dynamic["GR-HEC-SR140"])] == raw_tariffs


def test_content_hash_ignores_vat_spelling_but_not_price() -> None:
    base = {
        "currency": "EUR",
        "type": "AD_HOC_PAYMENT",
        "elements": [
            {
                "price_components": [
                    {"type": "ENERGY", "price": "0.4245", "vat": "6", "step_size": 1}
                ]
            }
        ],
    }
    spelled = json.loads(json.dumps(base))
    spelled["elements"][0]["price_components"][0]["vat"] = "6.0"
    pricier = json.loads(json.dumps(base))
    pricier["elements"][0]["price_components"][0]["price"] = "0.4300"
    h = Tariff.model_validate(base).content_hash
    assert Tariff.model_validate(spelled).content_hash == h
    assert Tariff.model_validate(pricier).content_hash != h
    assert len(h) == 64


def test_negative_price_is_rejected() -> None:
    doc = _raw("dynamic")
    loc = next(r for r in doc["Locations"] if r["id"] == "GR-PPC-Scs32622-L")
    loc["evses"][0]["connectors"][0]["_openapiTariffs"][0]["elements"][0]["price_components"][0][
        "price"
    ] = "-1"
    feed = parse_dynamic(_encode(doc))
    assert [e.location_id for e in feed.errors] == ["GR-PPC-Scs32622-L"]


# --- summary CLI ------------------------------------------------------------------------


def test_summaries_count_the_fixture() -> None:
    from ilektron_worker.ocpi.__main__ import summarize_dynamic, summarize_static

    s = summarize_static(parse_static(STATIC_BYTES))
    assert (s["locations"], s["record_errors"]) == (17, 0)
    assert s["published"] == 15  # GR-PPC-Scs32624-L and GR-EMU-S3267...-L are publish=false
    d = summarize_dynamic(parse_dynamic(DYNAMIC_BYTES))
    assert d["vat"]["6"] > 0 and d["vat"]["None"] > 0 and "6.0" not in d["vat"]
    assert d["tariff_types"]["DEFAULT"] > 0
    assert d["distinct_tariffs"] < d["tariffs"]
