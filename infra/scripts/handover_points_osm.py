"""Check config/handover_points.yaml against the OpenStreetMap extract it was read from.

Each point names its source element, an openstreetmap.org node or way. This script finds the
element in the extract and works out its position: a node's own, or for a closed way the centroid
of its outline in degrees, as PostGIS ST_Centroid gives it. The position has to round to the
file's lat and lon (5 decimals), and a centroid has to fall inside its outline.

It then lists what OSM maps within --radius metres of each point (car-rental desks, ferry
terminals, stations, terminals), with the distance from the point to each: to a node, or to the
nearest edge of an outline (0 inside it). With --compare FILE ({"points": {slug: [lat, lon]}}),
it also says how far each point is from that other position and which desks are near it.

    make handover-points-check [ARGS="--compare FILE"]

Exit status 1 when a point does not match its element. Φ4-T2, ADR 0025.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import osmium
import yaml

ROOT = Path(__file__).resolve().parents[2]
SOURCE = re.compile(r"https://www\.openstreetmap\.org/(node|way)/([1-9][0-9]*)")
EARTH_M = 6_371_008.8  # mean radius
HALF_STEP = 0.5e-5 + 1e-9  # a value rounds to the file's 5 decimals within this
# What places a handover point: listed when it lies within the radius.
NEARBY = {
    "amenity": {"car_rental", "ferry_terminal"},
    "aeroway": {"terminal"},
    "railway": {"station", "halt"},
    "building": {"train_station"},
}
SHOWN_TAGS = ("name", "name:en", "aeroway", "amenity", "railway", "place", "building", "wikidata")

LonLat = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Feature:
    ref: str  # "node/123" or "way/456"
    tags: dict[str, str]
    coords: tuple[LonLat, ...]  # one for a node; a way's nodes in order
    closed: bool

    @property
    def kind(self) -> str:
        return next(f"{k}={self.tags[k]}" for k in NEARBY if self.tags.get(k) in NEARBY[k])


def _is_nearby(tags: osmium.osm.TagList) -> bool:
    return any(tags.get(key) in values for key, values in NEARBY.items())


def read_extract(pbf: Path, refs: set[str]) -> tuple[str, dict[str, Feature], list[Feature]]:
    """The extract's replication time, the elements named in refs, and every nearby-kind feature."""
    processor = (
        osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
        .with_locations()
        .with_filter(osmium.filter.EmptyTagFilter())
    )
    stamp = processor.header.get("osmosis_replication_timestamp") or "unknown"
    node_ids = {int(r.split("/")[1]) for r in refs if r.startswith("node/")}
    way_ids = {int(r.split("/")[1]) for r in refs if r.startswith("way/")}
    found: dict[str, Feature] = {}
    nearby: list[Feature] = []
    for obj in processor:
        named = obj.id in (node_ids if obj.is_node() else way_ids)
        if not named and not _is_nearby(obj.tags):
            continue
        if obj.is_node():
            ref, coords, closed = f"node/{obj.id}", ((obj.location.lon, obj.location.lat),), False
        else:
            if not all(n.location.valid() for n in obj.nodes):
                raise SystemExit(f"way/{obj.id} has nodes without a location in the extract")
            ref = f"way/{obj.id}"
            coords = tuple((n.lon, n.lat) for n in obj.nodes)
            closed = obj.is_closed()
        feature = Feature(ref, {t.k: t.v for t in obj.tags}, coords, closed)
        if named:
            found[ref] = feature
        if _is_nearby(obj.tags):
            nearby.append(feature)
    return stamp, found, nearby


def haversine_m(a: LonLat, b: LonLat) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2
    h += math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_M * math.asin(math.sqrt(h))


def centroid(ring: Sequence[LonLat]) -> LonLat:
    """The area centroid of a closed ring in degrees, taken about its first vertex (precision)."""
    x0, y0 = ring[0]
    area = cx = cy = 0.0
    for (xa, ya), (xb, yb) in itertools.pairwise(ring):
        xa, ya, xb, yb = xa - x0, ya - y0, xb - x0, yb - y0
        cross = xa * yb - xb * ya
        area += cross
        cx += (xa + xb) * cross
        cy += (ya + yb) * cross
    return x0 + cx / (3 * area), y0 + cy / (3 * area)


def inside(ring: Sequence[LonLat], p: LonLat) -> bool:
    """Ray casting: whether p lies inside the closed ring."""
    x, y = p
    hit = False
    for (xa, ya), (xb, yb) in itertools.pairwise(ring):
        if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
            hit = not hit
    return hit


def distance_m(feature: Feature, p: LonLat) -> float:
    """From p to a node, or to the nearest edge of a way (0 inside a closed one)."""
    if len(feature.coords) == 1:
        return haversine_m(feature.coords[0], p)
    if feature.closed and inside(feature.coords, p):
        return 0.0
    # Metres on a plane tangent at p: exact enough within a few kilometres.
    kx = math.radians(1) * EARTH_M * math.cos(math.radians(p[1]))
    ky = math.radians(1) * EARTH_M
    pts = [((lon - p[0]) * kx, (lat - p[1]) * ky) for lon, lat in feature.coords]
    best = math.inf
    for (xa, ya), (xb, yb) in itertools.pairwise(pts):
        dx, dy = xb - xa, yb - ya
        t = 0.0 if dx == dy == 0 else -(xa * dx + ya * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        best = min(best, math.hypot(xa + t * dx, ya + t * dy))
    return best


def _within(nearby: list[Feature], p: LonLat, radius: float) -> list[tuple[float, Feature]]:
    """The features within radius of p, nearest first, each with its distance."""
    near = [(d, f) for f in nearby if (d := distance_m(f, p)) <= radius]
    return sorted(near, key=lambda df: df[0])


def _desks(near: list[tuple[float, Feature]], radius: float) -> str:
    """The car-rental desks among near: how many, and the nearest and farthest."""
    d = [m for m, f in near if f.tags.get("amenity") == "car_rental"]
    if not d:
        return f"no car_rental within {radius:.0f} m"
    return f"car_rental: {len(d)} within {radius:.0f} m, {d[0]:.0f} to {d[-1]:.0f} m"


def check(
    points: list[dict],
    found: dict[str, Feature],
    nearby: list[Feature],
    radius: float,
    compare: dict[str, list[float]],
) -> int:
    """Print the report; return how many points do not match their element."""
    bad = 0
    for point in points:
        slug, here = point["slug"], (float(point["lon"]), float(point["lat"]))
        match = SOURCE.fullmatch(str(point.get("source", "")))
        feature = found.get(f"{match[1]}/{match[2]}") if match else None
        lines: list[str] = []
        if match is None:
            problem = "source is not an openstreetmap.org node or way"
        elif feature is None:
            problem = f"{match[1]}/{match[2]} is not in the extract"
        else:
            problem = None
            if len(feature.coords) == 1:
                at, how = feature.coords[0], "node"
            elif feature.closed:
                at = centroid(feature.coords)
                where = "inside" if inside(feature.coords, at) else "OUTSIDE its outline"
                how = f"closed way of {len(feature.coords) - 1} nodes; centroid {where}"
                if not inside(feature.coords, at):
                    problem = "the centroid falls outside the outline"
            else:
                at, how = feature.coords[0], "open way"
                problem = "an open way has no single position"
            if abs(at[0] - here[0]) > HALF_STEP or abs(at[1] - here[1]) > HALF_STEP:
                problem = problem or "the file's lat/lon is not the element's position rounded"
            tags = " ".join(f"{k}={feature.tags[k]}" for k in SHOWN_TAGS if k in feature.tags)
            lines += [
                f"  source  {feature.ref}, {how}",
                f"  element {at[1]:.7f}, {at[0]:.7f}",
                f"  file    {here[1]}, {here[0]} ({haversine_m(at, here):.1f} m from the element)",
                f"  tags    {tags}",
            ]
        near = _within(nearby, here, radius)
        lines.append(f"  near    {_desks(near, radius)}")
        for d, f in near:
            if f.tags.get("amenity") == "car_rental":
                continue
            name, ref = f.tags.get("name"), f.tags.get("ref")
            label = (f" «{name}»" if name else "") + (f" ref={ref}" if ref else "")
            lines.append(f"          {d:4.0f} m  {f.kind}{label} {f.ref}")
        if slug in compare:
            then = (compare[slug][1], compare[slug][0])
            lines.append(
                f"  compare {compare[slug][0]}, {compare[slug][1]}: "
                f"{haversine_m(then, here):.0f} m away; "
                f"{_desks(_within(nearby, then, radius), radius)} of it"
            )
        bad += problem is not None
        print(f"{slug}: {'ok' if problem is None else 'FAILED, ' + problem}")
        print("\n".join(lines))
    return bad


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", type=Path, default=ROOT / "config/handover_points.yaml")
    parser.add_argument("--pbf", type=Path, default=ROOT / "data/osrm/greece-latest.osm.pbf")
    parser.add_argument("--radius", type=float, default=300.0, help="metres (default 300)")
    parser.add_argument("--compare", type=Path, help='JSON {"points": {slug: [lat, lon]}}')
    args = parser.parse_args(argv)

    points = yaml.safe_load(args.file.read_text(encoding="utf-8"))["points"]
    compare = json.loads(args.compare.read_text(encoding="utf-8"))["points"] if args.compare else {}
    refs = {f"{m[1]}/{m[2]}" for p in points if (m := SOURCE.fullmatch(str(p.get("source", ""))))}
    stamp, found, nearby = read_extract(args.pbf, refs)
    print(f"Extract: {args.pbf.name}, replicated to {stamp}")
    print(f"File: {args.file.name}, {len(points)} points\n")
    bad = check(points, found, nearby, args.radius, compare)
    print(f"\n{len(points) - bad} of {len(points)} points match their elements.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
