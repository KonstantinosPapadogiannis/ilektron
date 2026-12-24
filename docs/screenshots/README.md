# README screenshots

Captured on 24 December 2026 at about 22:07 (Athens time) from the dev stack on
`http://localhost:8740`, by [`design/tools/shot-readme.cjs`](../../design/tools/shot-readme.cjs)
(Playwright, Chromium with SwiftShader so the MapLibre basemap draws). Nothing in them is staged:

- station counts, statuses and power come from ΜΥΦΑΗ (the 22:02 update showed 4,345 stations), CC BY 4.0;
- the charging slip is the plan the page makes on load: Tesla Model Y Long Range AWD Launch Series
  from Athens International Airport, 20 → 80 %, ranked on OSRM roads;
- the forecast on the slip is MET Norway's Locationforecast for station 1, credited as its
  [terms](https://api.met.no/doc/License) ask;
- the fleet figures and curves come from the vehicle catalogue (Open EV Data plus the makers' sheets);
- the basemap is © OpenStreetMap contributors (ODbL), drawn from the Protomaps extract.

| File | What | Size |
|---|---|---|
| `home-fold.jpg` | Greek, 1440 × 900, the first screen | 1440 px |
| `home-slip.jpg`, `home-points.jpg`, `home-fleet.jpg`, `home-networks.png`, `home-drivers.jpg`, `home-contact.jpg`, `home-footer.png` | Greek, each section of the home page as a full-width band, sticky header released | 1440 px |
| `home-full.jpg` | Greek, the whole page, shot in 4000 px pieces, joined and scaled to half | 720 px |
| `en-fold.jpg`, `en-slip.jpg` | English, first screen and slip | 1440 px |
| `mobile-*.jpg` | Greek, one phone screen each (390 × 844 at dpr 2) | 780 px |
| `api-docs.png` | The OpenAPI docs at `/api/v1/docs`, tags vehicles to itineraries | 1440 px |

## Rerun

```bash
out=$(mktemp -d)
node design/tools/shot-readme.cjs "$out"
convert "$out"/el-1440-full-*.png -append "$out/el-1440-full.png"
j() { convert "$out/$1.png" -strip -sampling-factor 4:2:0 -quality "${3:-86}" -interlace JPEG "docs/screenshots/$2.jpg"; }
p() { convert "$out/$1.png" -strip -define png:compression-level=9 "docs/screenshots/$2.png"; }
j el-1440-fold home-fold; j el-1440-plan home-slip; j el-1440-points home-points; j el-1440-fleet home-fleet
p el-1440-networks home-networks; j el-1440-drivers home-drivers; j el-1440-contact home-contact; p el-1440-footer home-footer
j en-1440-fold en-fold; j en-1440-plan en-slip
for n in fold plan map points fleet networks; do j "el-390-$n" "mobile-$n" 84; done
convert "$out/el-1440-full.png" -strip -resize 720x -sampling-factor 4:2:0 -quality 80 -interlace JPEG docs/screenshots/home-full.jpg
convert "$out/api-docs.png" -strip -crop 1440x506+0+0 +repage -define png:compression-level=9 docs/screenshots/api-docs.png
```

Every file stays under the 1 MB limit of the pre-commit hook.

The set was shot again once the weather badge joined the slip (Φ4β-T3). Twelve files came out
byte for byte the same as the first set, taken at 20:55. Six changed: `home-slip.jpg`,
`en-slip.jpg`, `mobile-plan.jpg` and `home-full.jpg` gained the badge, and `home-networks.png`
and `mobile-networks.jpg` show the newer ΜΥΦΑΗ stamp. The plan ranked the same six chargers in
the same order both times.
