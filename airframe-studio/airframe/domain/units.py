"""Display-only conversions. Project files always store SI."""

from math import pi
from typing import Literal

from .types import Units

Quantity = Literal["length", "area", "mass", "angle", "speed"]
# Each factor is the SI magnitude of one display unit.
DISPLAY = {
    "metric": {
        "length": ("m", 1),
        "area": ("m²", 1),
        "mass": ("kg", 1),
        "angle": ("°", pi / 180),
        "speed": ("m/s", 1),
    },
    "imperial": {
        "length": ("in", 0.0254),
        "area": ("in²", 0.0254**2),
        "mass": ("lb", 0.45359237),
        "angle": ("°", pi / 180),
        "speed": ("mph", 0.44704),
    },
}


def from_si(value: float, quantity: Quantity, units: Units) -> tuple[float, str]:
    symbol, factor = DISPLAY[units][quantity]
    return value / factor, symbol


def to_si(value: float, quantity: Quantity, units: Units) -> float:
    return value * DISPLAY[units][quantity][1]
