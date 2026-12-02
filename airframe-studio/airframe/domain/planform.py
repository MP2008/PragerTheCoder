"""Exact strip integrals for the local, projected, piecewise-linear chord planform."""

from itertools import pairwise
from math import fsum, isfinite

from .components import LiftingSurface
from .types import Record


class Planform(Record):
    span_m: float
    area_m2: float
    mean_aerodynamic_chord_m: float
    aspect_ratio: float


def planform(surface: LiftingSurface) -> Planform:
    panels = [surface.right]
    if surface.layout == "mirrored":
        panels.append(surface.right)
    elif surface.left is not None:
        panels.append(surface.left)

    areas, second_integrals = [], []
    for stations in panels:
        for a, b in pairwise(stations):
            width = b.outboard_m - a.outboard_m
            c0, c1 = a.chord_m, b.chord_m
            areas.append(width * (c0 + c1) / 2)
            second_integrals.append(width * (c0 * c0 + c0 * c1 + c1 * c1) / 3)

    try:
        span = fsum(panel[-1].outboard_m for panel in panels)
        area = fsum(areas)
        mac = fsum(second_integrals) / area
        ar = span * span / area
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("planform dimensions exceed numeric range") from exc
    if not all(isfinite(x) and x > 0 for x in (span, area, mac, ar)):
        raise ValueError("planform dimensions exceed numeric range")
    return Planform(
        span_m=span, area_m2=area, mean_aerodynamic_chord_m=mac, aspect_ratio=ar
    )
