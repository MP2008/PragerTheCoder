"""Shared SI quantities and reference types."""

from math import pi
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, validate_default=True, frozen=True
    )


Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Positive = Annotated[Number, Field(gt=0)]
Nonnegative = Annotated[Number, Field(ge=0)]
Fraction = Annotated[Number, Field(ge=0, le=1)]
Deflection = Annotated[Number, Field(ge=-pi, le=pi)]
Key = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,63}$", max_length=64)
]
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Template = Literal["conventional", "delta", "flying_wing", "v_tail", "t_tail"]
Arrangement = Literal["tractor", "pusher"]
Units = Literal["metric", "imperial"]
Vector = tuple[Number, Number, Number]
Dimensions = tuple[Positive, Positive, Positive]


class Pose(Record):
    translation_m: Vector = (0, 0, 0)
    rotation_rad: Vector = (0, 0, 0)


class Material(Record):
    id: Key
    name: Name
    density_kg_m3: Positive
    young_modulus_pa: Positive | None = None
    shear_modulus_pa: Positive | None = None


class Airfoil(Record):
    id: Key
    family: Literal["naca4"]
    digits: Annotated[
        str, StringConstraints(pattern=r"^[0-9]{4}$", min_length=4, max_length=4)
    ]

    def model_post_init(self, context: object) -> None:
        camber, location, thickness = (
            int(self.digits[0]),
            int(self.digits[1]),
            int(self.digits[2:]),
        )
        if thickness == 0 or (camber == 0) != (location == 0):
            raise ValueError(
                "NACA 4-digit section requires positive thickness and consistent camber/location digits"
            )


class FlightCondition(Record):
    airspeed_m_s: Nonnegative
    angle_of_attack_rad: Number = 0
    sideslip_rad: Number = 0
    altitude_m: Number = 0
    density_kg_m3: Positive
    temperature_k: Positive
    dynamic_viscosity_pa_s: Positive
    gravity_m_s2: Positive
