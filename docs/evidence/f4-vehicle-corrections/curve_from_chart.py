"""Read kW per 5 % SoC off the two charging charts Audi publishes.

The images are Audi's, so they stay out of the repo: fetch them from the URLs in
README.md and pass the folder. The axes are placed from the tick labels, and the line's
centre is taken from its red pixels.

    python curve_from_chart.py <folder> > audi-curves.json
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass(frozen=True)
class Chart:
    file: str
    x0: float  # pixel of 0 % SoC
    x100: float
    y0: float  # pixel of 0 kW
    y175: float
    peak_kw: float  # Audi's own maximum: a reading above it is pixel error
    red_floor: int
    shaded: bool  # a glow under the line, so only its top edge is sharp


CHARTS = {
    "e-tron 55 quattro": Chart("8354-AudiUK00026206.jpg", 82, 533, 371.5, 80.5, 150, 190, True),
    "SQ8 e-tron": Chart("sq8-curve.png", 424, 1484, 933, 241.2, 170, 215, False),
}


def read(folder: Path, chart: Chart) -> list[dict[str, float]]:
    image = Image.open(folder / chart.file).convert("RGB")
    width, height = image.size

    def line(x: int) -> list[int]:
        if not 0 <= x < width:
            return []
        column = [(y, image.getpixel((x, y))) for y in range(height)]
        return [y for y, (r, g, b) in column if r > chart.red_floor and g < 60 and b < 95]

    points = []
    for soc in range(0, 101, 5):
        x = round(chart.x0 + (chart.x100 - chart.x0) * soc / 100)
        rows = next((found for dx in (0, -1, 1, -2, 2) if (found := line(x + dx))), None)
        if rows is None:
            continue
        y = rows[0] + 1 if chart.shaded else (rows[0] + rows[-1]) / 2
        kw = (chart.y0 - y) * 175 / (chart.y0 - chart.y175)
        points.append({"soc": soc, "kw": min(round(kw, 1), chart.peak_kw)})
    return points


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    print(json.dumps({name: read(folder, chart) for name, chart in CHARTS.items()}, indent=1))
