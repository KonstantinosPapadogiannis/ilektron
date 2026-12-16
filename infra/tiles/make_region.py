"""Builds greece-region.geojson, the extract region for infra/tiles/fetch.sh.

Greece from Natural Earth 10m admin 0 (public domain), buffered by 0.05 deg (about 5 km of
sea, so coastal tiles are not blank at high zoom) and simplified. Natural Earth 10m leaves
out Kastellorizo and the Diapontia islands, so two boxes cover them.

Run: uv run --with shapely python infra/tiles/make_region.py
"""

import json
import urllib.request
from pathlib import Path

from shapely.geometry import box, mapping, shape

SOURCE = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/"
    "geojson/ne_10m_admin_0_countries.geojson"
)
OUT = Path(__file__).with_name("greece-region.geojson")
NOTE = "Natural Earth 10m admin 0, GRC, buffered 0.05 deg + Kastellorizo, Diapontia boxes"

with urllib.request.urlopen(SOURCE) as response:
    countries = json.load(response)
greece = shape(
    next(f for f in countries["features"] if f["properties"]["ADM0_A3"] == "GRC")["geometry"]
)
region = (
    greece.buffer(0.05, resolution=4)
    .simplify(0.01)
    .union(box(29.45, 36.05, 29.70, 36.22))  # Kastellorizo, Ro, Strongyli
    .union(box(19.33, 39.78, 19.62, 39.90))  # Othonoi, Ereikoussa, Mathraki
)
OUT.write_text(
    json.dumps(
        {
            "type": "Feature",
            "properties": {"source": NOTE},
            "geometry": mapping(region),
        }
    )
)
print(OUT, [round(v, 3) for v in region.bounds])
