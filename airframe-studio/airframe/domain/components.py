"""Independent component inputs. All station coordinates are local SI dimensions."""

from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .types import (
    Arrangement,
    Deflection,
    Dimensions,
    Fraction,
    Key,
    Name,
    Nonnegative,
    Number,
    Pose,
    Positive,
    Record,
)


class ComponentBase(Record):
    id: Key
    name: Name
    parent_id: Key | None = None
    pose: Pose = Field(default_factory=Pose)


class Solid(Record):
    kind: Literal["solid"] = "solid"


class Shell(Record):
    kind: Literal["shell"]
    wall_m: Positive


class Structure(ComponentBase):
    material_id: Key
    construction: Annotated[Solid | Shell, Field(discriminator="kind")] = Field(
        default_factory=Solid
    )


class WingStation(Record):
    outboard_m: Nonnegative
    leading_edge_x_m: Number
    leading_edge_z_m: Number = 0
    chord_m: Positive
    twist_rad: Number = 0
    airfoil_id: Key


Half = Annotated[tuple[WingStation, ...], Field(min_length=2)]


class LiftingSurface(Structure):
    kind: Literal["lifting_surface"]
    role: Literal["main_wing", "horizontal_tail", "vertical_tail", "v_tail", "canard"]
    layout: Literal["mirrored", "independent", "single"]
    right: Half
    left: Half | None = None

    @model_validator(mode="after")
    def check_sections(self) -> Self:
        if (self.layout == "independent") != (self.left is not None):
            raise ValueError("supply left stations exactly when layout is independent")
        for side in (self.right, self.left):
            if side is None:
                continue
            if side[0].outboard_m != 0:
                raise ValueError("each panel must start at outboard_m = 0")
            if any(b.outboard_m <= a.outboard_m for a, b in pairwise(side)):
                raise ValueError("outboard station coordinates must strictly increase")
        if self.left and self.left[0] != self.right[0]:
            raise ValueError("independent panels must share one root section")
        return self


class BodyStation(Record):
    x_m: Nonnegative
    center_z_m: Number = 0
    width_m: Positive
    height_m: Positive


class Fuselage(Structure):
    kind: Literal["fuselage"]
    section: Literal["ellipse", "circle", "rectangle"]
    stations: Annotated[tuple[BodyStation, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def check_sections(self) -> Self:
        if self.stations[0].x_m != 0 or any(
            b.x_m <= a.x_m for a, b in pairwise(self.stations)
        ):
            raise ValueError("fuselage stations must increase from x_m = 0")
        if self.section == "circle" and any(
            s.width_m != s.height_m for s in self.stations
        ):
            raise ValueError("circular stations require equal width and height")
        return self


class Equipment(ComponentBase):
    kind: Literal["equipment"]
    role: Literal[
        "battery",
        "esc",
        "servo",
        "receiver",
        "flight_controller",
        "ballast",
        "payload",
        "other",
    ]
    mass_kg: Positive
    dimensions_m: Dimensions
    capacity_c: Positive | None = None
    voltage_v: Positive | None = None

    @model_validator(mode="after")
    def check_battery(self) -> Self:
        if self.role != "battery" and (
            self.capacity_c is not None or self.voltage_v is not None
        ):
            raise ValueError("only batteries accept charge capacity and voltage")
        return self


class Motor(ComponentBase):
    kind: Literal["motor"]
    arrangement: Arrangement
    mass_kg: Positive
    dimensions_m: Dimensions
    static_thrust_n: Nonnegative | None = None
    shaft_power_w: Nonnegative | None = None
    propeller_diameter_m: Positive | None = None
    propeller_pitch_m: Positive | None = None
    propeller_efficiency: Fraction | None = None


class ControlSurface(ComponentBase):
    kind: Literal["control"]
    role: Literal[
        "elevator", "rudder", "aileron", "flap", "elevon", "ruddervator", "spoiler"
    ]
    parent_id: Key
    side: Literal["right", "left", "both"]
    span_start: Fraction
    span_end: Fraction
    chord_fraction: Annotated[Number, Field(gt=0, lt=1)]
    hinge_gap_m: Nonnegative = 0
    min_deflection_rad: Deflection
    max_deflection_rad: Deflection
    deflection_rad: Deflection = 0

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        if self.span_start >= self.span_end:
            raise ValueError("control span_end must exceed span_start")
        if (
            not self.min_deflection_rad
            <= self.deflection_rad
            <= self.max_deflection_rad
        ):
            raise ValueError("control command must fall inside its travel")
        return self


Component = Annotated[
    LiftingSurface | Fuselage | Equipment | Motor | ControlSurface,
    Field(discriminator="kind"),
]
