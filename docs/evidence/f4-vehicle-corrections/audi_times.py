"""Charge time of each Audi family under every candidate curve, next to Audi's own.

Same sum as chargeMinutes in apps/web/src/lib/charging.ts: 1 % steps, power at the
midpoint, charger never the limit.

    python audi_times.py <pinned ev-data.json> audi-curves.json
"""

import json
import sys
from itertools import pairwise
from pathlib import Path

Curve = list[tuple[float, float]]


def kw_at(curve: Curve, soc: float) -> float:
    if soc <= curve[0][0]:
        return curve[0][1]
    for (s1, p1), (s2, p2) in pairwise(curve):
        if s1 <= soc <= s2:
            return p1 + (p2 - p1) * (soc - s1) / (s2 - s1)
    return curve[-1][1]


def minutes(curve: Curve, kwh: float, start: int, end: int) -> float:
    return sum(kwh / 100 / kw_at(curve, soc + 0.5) * 60 for soc in range(start, end))


def fitted(peak: float, plateau: float) -> Curve:
    return [(0, peak), (plateau, peak), (100, 0.2 * peak)]


def fit(peak: float, kwh: float, start: int, end: int, official: float) -> float:
    """The SoC up to which the peak must hold for the sum to equal the official time."""
    low, high = 1.0, 95.0
    for _ in range(50):
        middle = (low + high) / 2
        if minutes(fitted(peak, middle), kwh, start, end) > official:
            low = middle
        else:
            high = middle
    return low


# family, usable kWh, official kW, (from, to, minutes), 1C row, twin, official chart
FAMILIES = [
    ("e-tron 55 quattro", 86.5, 150, (5, 80, 30), "b297de72", "99c63b50", "e-tron 55 quattro"),
    ("Q4 45 (2023)", 77, 135, (10, 80, 28), "5b43a58f", "103ea134", None),
    ("Q4 55 quattro (2023)", 77, 175, (10, 80, 28), "5c8679af", "80a8992c", None),
    ("Q8 50", 89, 150, (10, 80, 28), "79dbb8f4", "e3656381", None),
    ("SQ8", 106, 170, (10, 80, 31), "685585ca", "4e07cf56", "SQ8 e-tron"),
    ("e-tron GT quattro", 84, 270, (5, 80, 22.5), "7b1c3e1c", "c945af76", None),
]


def main() -> None:
    cars = {car["id"][:8]: car for car in json.loads(Path(sys.argv[1]).read_text())["data"]}
    charts = json.loads(Path(sys.argv[2]).read_text())

    def source_minutes(car_id: str, start: int, end: int) -> float:
        car = cars[car_id]
        curve = [(p["percentage"], p["power"]) for p in car["dc_charger"]["charging_curve"]]
        return minutes(curve, car["usable_battery_size"], start, end)

    print(f"{'family':22}{'SoC':>8}{'Audi':>7}{'1C row':>8}{'twin':>7}{'flat':>7}{'chart':>7}  fit")
    for name, kwh, peak, (start, end, official), one_c, twin, chart in FAMILIES:
        flat = minutes([(0, peak), (100, peak)], kwh, start, end)
        curve = [(p["soc"], p["kw"]) for p in charts[chart]] if chart else None
        drawn = f"{minutes(curve, kwh, start, end):.1f}" if curve else "-"
        plateau = fit(peak, kwh, start, end, official)
        check = minutes(fitted(peak, plateau), kwh, start, end)
        print(
            f"{name:22}{f'{start}-{end}':>8}{official:>7}{source_minutes(one_c, start, end):>8.1f}"
            f"{source_minutes(twin, start, end):>7.1f}{flat:>7.1f}{drawn:>7}"
            f"  {peak} kW to {plateau:.1f} %, then {0.2 * peak:.0f} kW at 100 % = {check:.1f} min"
        )


if __name__ == "__main__":
    main()
