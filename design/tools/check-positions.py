#!/usr/bin/env python3
"""Are the stations where we say they are? Compares the API with the registry's own file.

    uv venv /tmp/geo && uv pip install --python /tmp/geo pmtiles mapbox-vector-tile shapely
    /tmp/geo/bin/python design/tools/check-positions.py FEED.zip TILES.pmtiles [http://127.0.0.1:8740/api]

FEED.zip is GR.IDRO.static.data.latest.json.zip as downloaded. Four questions:
1. does the API give every published station, at the coordinates the operator declared?
2. does any fall outside Greece's box, or in the sea of our own basemap?
3. does the position contradict the declared address: over 60 km from every other station of the same
   city and of the same postal area? (These are read by eye before they are called wrong.)
4. how many stations share one spot, and how many are given to 100 m or worse?
"""

import collections
import gzip
import json
import math
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import zipfile

import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
from shapely.geometry import Point, shape

FEED, TILES = sys.argv[1:3]
BASE = sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:8740/api"
ZOOM = 15
GREEK = dict(zip("αβγδεζηθικλμνξοπρστυφχψως", "a v g d e z i th i k l m n x o p r s t i f ch ps o s".split(), strict=True))


def km(a, b):
    (lo, la), (lp, lb) = ((math.radians(x) for x in p) for p in (a, b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def city_key(name):
    """«ΛΑΜΙΑ» and «Lamia» as one: Greek letters by sound, then the spellings that vary."""
    text = "".join(c for c in unicodedata.normalize("NFD", str(name or "").lower()) if not unicodedata.combining(c))
    for a, b in (("ου", "ou"), ("ει", "i"), ("αι", "e"), ("μπ", "b"), ("ντ", "d")):
        text = text.replace(a, b)
    text = re.sub(r"[^a-z]", "", "".join(GREEK.get(c, c) for c in text))
    for a, b in (("ei", "i"), ("ai", "e"), ("y", "i"), ("ph", "f"), ("h", ""), ("b", "v"), ("nt", "d"), ("c", "k")):
        text = text.replace(a, b)
    return text


def declared():
    raw = zipfile.ZipFile(FEED)
    data = json.loads(raw.read(raw.namelist()[0]).decode("utf-8-sig"))
    return data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list))


def served():
    items, cursor = [], ""
    while True:
        with urllib.request.urlopen(f"{BASE}/v1/stations?limit=100{cursor}") as r:  # noqa: S310
            page = json.load(r)
        items += page["items"]
        if not page.get("next_cursor"):
            return items
        cursor = "&cursor=" + urllib.parse.quote(page["next_cursor"], safe="")


def in_water(points):
    reader, side = Reader(MmapSource(open(TILES, "rb"))), 2**ZOOM  # noqa: SIM115
    tiles = collections.defaultdict(list)
    for s, (lon, lat) in points:
        x = (lon + 180) / 360 * side
        y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * side
        tiles[int(x), int(y)].append((s, x % 1, y % 1, lat))
    for (x, y), here in tiles.items():
        raw = reader.get(ZOOM, x, y)
        raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        water = mapbox_vector_tile.decode(raw, default_options={"y_coord_down": True}).get("water")
        if not water:
            continue
        shapes = [(shape(f["geometry"]).buffer(0), f["properties"].get("kind")) for f in water["features"] if "Polygon" in f["geometry"]["type"]]
        for s, fx, fy, lat in here:
            at = Point(fx * water["extent"], fy * water["extent"])
            for area, kind in shapes:
                if area.contains(at):
                    metres = area.boundary.distance(at) / water["extent"] * 40075016.7 * math.cos(math.radians(lat)) / side
                    yield round(metres), kind, s
                    break


feed = {x["id"]: x for x in declared()}
public = {i: x for i, x in feed.items() if x.get("publish")}
api = {s["id"]: s for s in served()}
place = {i: (float(s["lon"]), float(s["lat"])) for i, s in api.items()}
apart = [km(place[i], (float(x["coordinates"]["longitude"]), float(x["coordinates"]["latitude"]))) * 1000 for i, x in public.items() if i in api]
print(f"registry: {len(feed)} stations, {len(public)} published; API: {len(api)}")
print(f"published but not served: {len(public.keys() - api.keys())}; served but not published: {len(api.keys() - public.keys())}")
print(f"compared {len(apart)} positions, furthest apart {max(apart):.1f} m")
print(f"outside 19.3-29.7 E, 34.7-41.8 N: {sum(not (19.3 <= x <= 29.7 and 34.7 <= y <= 41.8) for x, y in place.values())}")
wet = sorted(in_water([(s, place[i]) for i, s in api.items()]), key=lambda w: -w[0])
print(f"in water on our basemap: {len(wet)}, of them over 5 m from the shore: {sum(w[0] > 5 for w in wet)}")
for metres, kind, s in wet:
    print(f"  {metres} m, {kind}: {s['id']} {s['name']}, {s['city']}")

towns, areas = collections.defaultdict(list), collections.defaultdict(list)
postal = {i: re.sub(r"\D", "", str(x.get("postal_code") or "")) for i, x in feed.items()}
for i in api:
    towns[city_key(feed[i]["city"])].append(i)
    if len(postal[i]) == 5:
        areas[postal[i][:3]].append(i)
print("over 60 km from every other station of the same city and of the same postal area, or alone in its city:")
for i, s in api.items():
    def nearest(group, me=i):
        return min((km(place[me], place[o]) for o in group if o != me), default=None)
    town, area = nearest(towns[city_key(feed[i]["city"])]), nearest(areas[postal[i][:3]]) if len(postal[i]) == 5 else None
    if area and area > 60 and (town is None or town > 60):
        print(f"  {i} {s['name']}: «{feed[i]['address'].strip()}, {s['city']} {postal[i]}», at {s['lat']}, {s['lon']}; city {town and round(town)} km, postal area {round(area)} km")
spots = collections.Counter(place.values())
print(f"sharing one spot: {sum(n for n in spots.values() if n > 1)} stations in {sum(n > 1 for n in spots.values())} places")
print(f"given with three decimals or fewer (100 m): {sum(min(len(s['lat'].partition('.')[2]), len(s['lon'].partition('.')[2])) <= 3 for s in api.values())}")
