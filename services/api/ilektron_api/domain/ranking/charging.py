"""Charging power, time and energy for a vehicle at a connector (features.md §M2, ADR 0026).

The power at the plug is the least of what the vehicle and the connector allow: on AC
the on-board charger, over the phases both sides have; on DC the charging curve, the
vehicle's maximum and the connector's rating. Nothing is assumed: without the on-board
charger and its phases there is no AC plan, without a curve no DC plan (ADR 0024).

Losses are an explicit assumption (``config/ranking.yaml``): the connector meters, and
the tariff bills, the energy stored over ``1 - loss``, and the battery takes the plug's
power times ``1 - loss``. The curve is the importer's (``parse_curve``): sorted, at least
two points, every power above zero, so the power between two points never reaches zero.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

Current = Literal["AC", "DC"]
PlanReason = Literal["no_port", "no_obc", "no_phases", "no_curve"]

# The source's port vocabulary (Open EV Data) to the registry's connector standards.
# ``tesla_suc``, the Supercharger's own plug, has no registry socket, and no vehicle
# port takes ``DOMESTIC_F``.
AC_PORT_TO_SOCKET: Mapping[str, str] = {"type2": "IEC_62196_T2", "type1": "IEC_62196_T1"}
DC_PORT_TO_SOCKET: Mapping[str, str] = {
    "ccs": "IEC_62196_T2_COMBO",
    "tesla_ccs": "IEC_62196_T2_COMBO",
    "chademo": "CHADEMO",
}
# The phases of an AC connector, from its OCPI power type; the registry has these two.
AC_PHASES: Mapping[str, int] = {"AC_1_PHASE": 1, "AC_3_PHASE": 3}
# A rating below this (the registry has 0.0 and 0.1 kW) is a data error, not a charger.
MIN_KW = 1.0


@dataclass(frozen=True)
class LossBand:
    """The loss measured at ``from_kw``, which holds up to the next band's power."""

    from_kw: float
    fraction: float


@dataclass(frozen=True)
class Losses:
    ac: tuple[LossBand, ...]  # sorted by from_kw
    dc: float

    def ac_fraction(self, kw: float) -> float:
        """The loss measured at the highest power at or below ``kw``; below the lowest
        measurement, the lowest one's."""
        fraction = self.ac[0].fraction
        for band in self.ac:
            if band.from_kw <= kw:
                fraction = band.fraction
        return fraction


@dataclass(frozen=True)
class Vehicle:
    usable_kwh: float
    obc_kw: float | None
    ac_phases: int | None
    ac_ports: tuple[str, ...]
    dc_ports: tuple[str, ...]
    dc_max_kw: float | None
    dc_curve: tuple[tuple[float, float], ...] | None  # (SoC %, kW at the plug), by SoC


@dataclass(frozen=True)
class Connector:
    standard: str
    power_type: str
    kw: float | None


@dataclass(frozen=True)
class Charge:
    current: Current
    kw: float  # the session's average power at the plug
    loss: float
    kwh_stored: float
    kwh_billed: float  # what the connector meters: stored / (1 - loss)
    minutes: float


def _sockets(ports: Iterable[str], table: Mapping[str, str]) -> set[str]:
    return {table[p] for p in ports if p in table}


def plan_reasons(vehicle: Vehicle) -> dict[Current, PlanReason | None]:
    """Why the vehicle has no AC or no DC plan; None where it has one."""
    ac: PlanReason | None = None
    if not _sockets(vehicle.ac_ports, AC_PORT_TO_SOCKET):
        ac = "no_port"
    elif vehicle.obc_kw is None:
        ac = "no_obc"
    elif vehicle.ac_phases is None:
        ac = "no_phases"
    dc: PlanReason | None = None
    if not _sockets(vehicle.dc_ports, DC_PORT_TO_SOCKET):
        dc = "no_port"
    elif not vehicle.dc_curve:
        dc = "no_curve"
    return {"AC": ac, "DC": dc}


def _match(vehicle: Vehicle, connector: Connector) -> tuple[Current, float] | None:
    kw = connector.kw
    if kw is None or kw < MIN_KW:
        return None
    if connector.power_type == "DC":
        fits = connector.standard in _sockets(vehicle.dc_ports, DC_PORT_TO_SOCKET)
        return ("DC", kw) if fits else None
    if connector.power_type in AC_PHASES:
        fits = connector.standard in _sockets(vehicle.ac_ports, AC_PORT_TO_SOCKET)
        return ("AC", kw) if fits else None
    return None


def current_for(vehicle: Vehicle, connector: Connector) -> Current | None:
    """The current the connector charges the vehicle on; None when its socket fits none
    of the vehicle's ports, or its rating is unknown or below ``MIN_KW``."""
    match = _match(vehicle, connector)
    return None if match is None else match[0]


def _curve_kw(curve: Sequence[tuple[float, float]], soc: float) -> float:
    """Linear between the points; flat before the first and after the last."""
    if soc <= curve[0][0]:
        return curve[0][1]
    for (s0, k0), (s1, k1) in pairwise(curve):
        if soc <= s1:
            return k0 + (k1 - k0) * (soc - s0) / (s1 - s0)
    return curve[-1][1]


def charge(
    vehicle: Vehicle, connector: Connector, soc_from: int, soc_to: int, losses: Losses
) -> Charge | None:
    """Charging from ``soc_from`` to ``soc_to`` (% of usable), or None without a plan."""
    if not 0 <= soc_from < soc_to <= 100:
        raise ValueError("soc_to must be above soc_from, both within 0 to 100")
    match = _match(vehicle, connector)
    if match is None:
        return None
    current, plug_kw = match
    stored = vehicle.usable_kwh * (soc_to - soc_from) / 100
    if current == "AC":
        obc, car_phases = vehicle.obc_kw, vehicle.ac_phases
        if obc is None or car_phases is None:
            return None
        point_phases = AC_PHASES[connector.power_type]
        kw = min(car_phases, point_phases) * min(obc / car_phases, plug_kw / point_phases)
        loss = losses.ac_fraction(kw)
        billed = stored / (1 - loss)
        return Charge("AC", kw, loss, stored, billed, billed / kw * 60)
    curve = vehicle.dc_curve
    if not curve:
        return None
    cap = plug_kw if vehicle.dc_max_kw is None else min(plug_kw, vehicle.dc_max_kw)
    loss = losses.dc
    step = vehicle.usable_kwh / 100
    hours = sum(
        step / (min(_curve_kw(curve, soc + 0.5), cap) * (1 - loss))
        for soc in range(soc_from, soc_to)
    )
    billed = stored / (1 - loss)
    return Charge("DC", billed / hours, loss, stored, billed, hours * 60)
