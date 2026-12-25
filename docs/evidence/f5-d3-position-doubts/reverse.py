"""Where does each candidate's point fall? One Nominatim reverse lookup per station.

    python3 docs/evidence/f5-d3-position-doubts/reverse.py < candidates.jsonl > reverse.jsonl

Nominatim's usage policy allows at most one request a second; this waits 1.1 s between them.
The answers are © OpenStreetMap contributors, ODbL.
"""

import json
import sys
import time
import urllib.parse
import urllib.request

URL = "https://nominatim.openstreetmap.org/reverse"
AGENT = "station-position-review/0.1 (one-off, under 50 lookups)"
KEEP = [
    "amenity",
    "shop",
    "tourism",
    "road",
    "hamlet",
    "village",
    "town",
    "suburb",
    "city_district",
    "city",
    "municipality",
    "county",
    "state",
    "postcode",
]


def lookup(lat: float, lon: float) -> dict:
    query = urllib.parse.urlencode(
        {"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "accept-language": "el"}
    )
    # URL is the fixed https constant above, never a value read from input.
    request = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
        return json.load(response)


for line in sys.stdin:
    station = json.loads(line)
    answer = lookup(station["lat"], station["lon"])
    address = answer.get("address", {})
    station["osm"] = {k: address[k] for k in KEEP if k in address}
    station["osm_name"] = answer.get("name") or None
    print(json.dumps(station, ensure_ascii=False), flush=True)
    time.sleep(1.1)
