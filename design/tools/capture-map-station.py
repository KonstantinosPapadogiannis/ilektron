#!/usr/bin/env python3
"""Saves the API's own answers as the fixtures of design/mockup-map-station (Φ5-T1).

    uv run python design/tools/capture-map-station.py [--base http://127.0.0.1:8740/api]
        [--at 23.94718,37.93605] [--radius 10] [--case ready=ID ...] [--out DIR] [--db DSN]

Every file under fixtures/ holds {"request", "sent", "status", "body"} with the body exactly as the API
sent it. `now` in meta.json is the capture's time: the mockup counts ages from it, so a
fixture never pretends to be live.

Two things a page needs are not in the API yet: opening hours and the operator's website.
With --db they are read from the same database, from the registry's own fields, into
not-in-api.json, and the mockup's README lists them as work for the API.
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
KWH = ("10", "30", "50")


def call(base: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(  # noqa: S310 (the local API)
        base + path, data=data, headers={"Content-Type": "application/json"} if data else {}
    )
    while True:
        try:
            with urllib.request.urlopen(request, timeout=30) as r:  # noqa: S310
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429:  # the API's own limit: wait as it asks
                time.sleep(int(e.headers.get("Retry-After", "5")))
                continue
            status, raw = e.code, e.read()
        asked = f"{'POST' if data else 'GET'} {path}"
        return {"request": asked, "sent": body, "status": status, "body": json.loads(raw)}


def km(a: dict[str, Any], b: dict[str, Any]) -> float:
    (la, lo), (lb, lp) = ((math.radians(float(x["lat"])), math.radians(float(x["lon"]))) for x in (a, b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def pages_near(base: str, at: str, radius: int) -> list[dict[str, Any]]:
    return pages_of(base, f"near={at}&radius_km={radius}&")


def pages_of(base: str, where: str = "") -> list[dict[str, Any]]:
    pages, cursor = [], ""
    while True:
        page = call(base, f"/v1/stations?{where}limit=100{cursor}")
        pages.append(page)
        if not page["body"].get("next_cursor"):
            return pages
        cursor = f"&cursor={quote(page['body']['next_cursor'])}"


def quote(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def whole_country(base: str) -> tuple[dict[str, Any], list[str]]:
    """Every published station with its status and tariffs, small enough for a page to carry.

    The pages are the API's own. Its tariff answers repeat the same few price lists for every
    connector, so each list is kept once and the connectors point to it.
    """
    pages = pages_of(base)
    ids = [s["id"] for page in pages for s in page["body"]["items"]]
    with ThreadPoolExecutor(8) as pool:
        answers = pool.map(lambda i: call(base, f"/v1/stations/{quote(i)}/tariffs"), ids)
    lists: dict[int, dict[str, Any]] = {}
    links: dict[str, list[list[int]]] = {}
    for i, answer in zip(ids, answers, strict=True):
        for t in answer["body"]["tariffs"]:
            lists[t["tariff_id"]] = {k: v for k, v in t.items() if k not in ("connector_id", "position")}
            links.setdefault(i, []).append([t["connector_id"], t["tariff_id"]])
    return {"pages": pages, "tariffs": lists, "links": links}, ids


async def not_in_api(dsn: str, ids: list[str]) -> dict[str, Any]:
    import asyncpg

    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(
            "SELECT l.id, l.twentyfourseven, l.opening_times, o.website FROM locations l"
            " JOIN operators o ON o.id = l.operator_id WHERE l.id = ANY($1::text[])",
            ids,
        )
    finally:
        await conn.close()
    out = {}
    for r in rows:
        times = json.loads(r["opening_times"]) if r["opening_times"] else {}
        out[r["id"]] = {
            "twentyfourseven": r["twentyfourseven"],
            "regular_hours": times.get("regular_hours") or [],
            "website": r["website"],
        }
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8740/api")
    p.add_argument("--at", default="23.94718,37.93605", help="lon,lat of the map's area")
    p.add_argument("--radius", type=int, default=10)
    p.add_argument("--point", default="ath-airport")
    p.add_argument("--case", action="append", default=[], help="state=station id, a page to save")
    p.add_argument("--source", default="", help="where the data come from, printed on the mockup")
    p.add_argument("--all", action="store_true", help="every station of the country, for the map")
    p.add_argument("--quiet-case", help="state=base: save that page from an API with another clock")
    p.add_argument("--out", type=Path, default=ROOT / "design/mockup-map-station/fixtures")
    p.add_argument("--now", help="the API's clock, when it runs with a pinned one")
    p.add_argument("--db", help="postgresql://… for the fields the API lacks")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    def save(name: str, value: Any) -> None:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        (a.out / f"{name}.json").write_text(text + "\n", encoding="utf-8")
        print(f"{name}.json {len(text) // 1024 + 1} KB")

    now = a.now or datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    cases = dict(c.split("=", 1) for c in a.case)
    if a.all:
        country, all_ids = whole_country(a.base)
        if a.db:
            fields = asyncio.run(not_in_api(a.db, all_ids))
            country["open_247"] = [i for i in all_ids if fields[i]["twentyfourseven"]]
        text = json.dumps(country, ensure_ascii=False, separators=(",", ":"))
        (a.out / "all.json.gz").write_bytes(gzip.compress(text.encode(), 9, mtime=0))
        size = (a.out / "all.json.gz").stat().st_size
        print(f"all.json.gz {size // 1024} KB, {len(all_ids)} stations")
    save("networks", call(a.base, "/v1/networks"))
    save("sync", call(a.base, "/v1/sync/status"))
    save("points", call(a.base, "/v1/handover/points"))
    save(f"point-{a.point}", call(a.base, f"/v1/handover/points/{a.point}"))
    save("point-missing", call(a.base, "/v1/handover/points/no-such-point"))
    save("station-missing", call(a.base, "/v1/stations/no-such-station"))

    pages = pages_near(a.base, a.at, a.radius)
    save("area", pages)
    ids = [s["id"] for page in pages for s in page["body"]["items"]]

    other = dict([a.quiet_case.split("=", 1)]) if a.quiet_case else {}
    details = {i: call(other.get(k, a.base), f"/v1/stations/{quote(i)}") for k, i in cases.items()}
    # The API lists stations near a point by newest change and without a distance, so the nearest three
    # of each saved page are picked here and their own answers saved.
    nearby = {}
    for i, detail in list(details.items()):
        me = detail["body"]
        found = [x for p in pages_near(a.base, f"{me['lon']},{me['lat']}", 10) for x in p["body"]["items"]]
        nearby[i] = [x["id"] for x in sorted(found, key=lambda x: km(me, x)) if x["id"] != i][:3]
    save("nearby", nearby)
    extra = [x for three in nearby.values() for x in three]
    neighbours = {i: call(a.base, f"/v1/stations/{quote(i)}") for i in dict.fromkeys(extra)}
    save("neighbours", neighbours)
    save("stations", details)
    everyone = list(dict.fromkeys([*cases.values(), *extra] if a.all else [*ids, *cases.values(), *extra]))
    save("tariffs", {i: call(a.base, f"/v1/stations/{quote(i)}/tariffs") for i in everyone})

    # One estimate per kind of connector on each saved page: same socket, power and tariffs.
    estimates = []
    tariffs = json.loads((a.out / "tariffs.json").read_text(encoding="utf-8"))
    for i, detail in details.items():
        priced: dict[int, list[int]] = {}
        for t in tariffs[i]["body"]["tariffs"]:
            priced.setdefault(t["connector_id"], []).append(t["tariff_id"])
        kinds = {}
        for e in detail["body"]["evses"]:
            for c in e["connectors"]:
                key = (c["standard"], c["power_type"], c["kw"], *priced.get(c["id"], []))
                kinds.setdefault(key, c)
        for c in kinds.values():
            for kwh in KWH:
                sent = {
                    "connector_id": c["id"],
                    "kwh": kwh,
                    "minutes": 30 if c["power_type"] == "DC" else 180,
                    "start_at": now,
                }
                estimates.append(call(a.base, "/v1/cost/estimate", sent))
    save("estimates", estimates)
    if a.db:
        save("not-in-api", asyncio.run(not_in_api(a.db, everyone)))
    meta = {"now": now, "source": a.source, "at": a.at, "radius_km": a.radius, "point": a.point}
    save("meta", {**meta, "cases": cases})


if __name__ == "__main__":
    main()
