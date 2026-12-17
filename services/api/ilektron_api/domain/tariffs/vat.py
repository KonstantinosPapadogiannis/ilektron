"""VAT per OCPI price component (features.md §M1).

``vat`` missing means "not declared": the net amount stands, no rate is assumed.
24% on ENERGY is flagged for ``data_quality_issues`` (M13); the same rate on
PARKING_TIME is a legal standard rate and raises nothing.
"""

from __future__ import annotations

from decimal import Decimal

HIGH_VAT_RATE = Decimal("24")


def normalize_vat(raw: str | Decimal | None) -> Decimal | None:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    rate = Decimal(raw) if isinstance(raw, str) else raw
    if rate == rate.to_integral_value():
        return rate.quantize(Decimal(1))
    return rate


def is_high_vat_energy(component_type: str, vat_rate: Decimal | None) -> bool:
    return component_type == "ENERGY" and vat_rate == HIGH_VAT_RATE
