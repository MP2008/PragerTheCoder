"""Editable example layouts for software review. Dimensions are illustrative."""

from math import pi, radians
from typing import Annotated
from uuid import uuid4

from pydantic import Field

from .domain.components import (
    BodyStation,
    ControlSurface,
    Equipment,
    Fuselage,
    LiftingSurface,
    Motor,
    WingStation,
)
from .domain.project import Project
from .domain.types import (
    Airfoil,
    Arrangement,
    FlightCondition,
    Material,
    Name,
    Pose,
    Record,
    Template,
    Units,
)


class NewProject(Record):
    name: Name = "Untitled aircraft"
    template: Template = "conventional"
    motor_count: Annotated[int, Field(strict=True, ge=0, le=32)] = 1
    arrangement: Arrangement = "tractor"
    display_units: Units = "metric"


def surface(
    identifier,
    role,
    span,
    root,
    tip,
    sweep_offset,
    position,
    *,
    layout="mirrored",
    rise=0.0,
    rotation=(0, 0, 0),
    parent=None,
):
    airfoil = "naca2412" if role == "main_wing" else "naca0012"
    return LiftingSurface(
        id=identifier,
        name=identifier.replace("-", " ").title(),
        kind="lifting_surface",
        role=role,
        layout=layout,
        material_id="example-foam",
        parent_id=parent,
        pose=Pose(translation_m=position, rotation_rad=rotation),
        right=(
            WingStation(
                outboard_m=0, leading_edge_x_m=0, chord_m=root, airfoil_id=airfoil
            ),
            WingStation(
                outboard_m=span,
                leading_edge_x_m=sweep_offset,
                leading_edge_z_m=rise,
                chord_m=tip,
                airfoil_id=airfoil,
            ),
        ),
    )


def control(identifier, role, owner, *, side="both", start=0.1, end=0.95):
    return ControlSurface(
        kind="control",
        id=identifier,
        name=identifier.title(),
        role=role,
        parent_id=owner,
        side=side,
        span_start=start,
        span_end=end,
        chord_fraction=0.25,
        min_deflection_rad=radians(-20),
        max_deflection_rad=radians(20),
    )


def create_project(settings: NewProject) -> Project:
    family = settings.template
    has_body = family != "flying_wing"
    body = "fuselage" if has_body else None
    parts = []
    if has_body:
        stations = [
            (0.0, 0.02, 0.025),
            (0.17, 0.085, 0.10),
            (0.37, 0.10, 0.115),
            (0.91, 0.03, 0.035),
        ]
        parts.append(
            Fuselage(
                kind="fuselage",
                id="fuselage",
                name="Fuselage",
                material_id="example-foam",
                section="ellipse",
                stations=tuple(
                    BodyStation(x_m=x, width_m=w, height_m=h) for x, w, h in stations
                ),
            )
        )
    chords = {"delta": (0.54, 0.035, 0.49), "flying_wing": (0.32, 0.13, 0.22)}
    root, tip, sweep = chords.get(family, (0.22, 0.14, 0.05))
    parts.append(
        surface(
            "main-wing",
            "main_wing",
            0.6,
            root,
            tip,
            sweep,
            (0.24, 0, 0.045),
            parent=body,
        )
    )
    tailless = family in ("delta", "flying_wing")
    role = "elevon" if tailless else "aileron"
    parts.append(control(role, role, "main-wing", start=0.45))
    if family == "v_tail":
        parts.append(
            surface(
                "v-tail",
                "v_tail",
                0.19,
                0.14,
                0.08,
                0.04,
                (0.76, 0, 0.02),
                rise=0.14,
                parent=body,
            )
        )
        parts.append(control("ruddervator", "ruddervator", "v-tail"))
    elif family != "flying_wing":
        parts.append(
            surface(
                "fin",
                "vertical_tail",
                0.16,
                0.16,
                0.07,
                0.06,
                (0.75, 0, 0.03),
                layout="single",
                rotation=(pi / 2, 0, 0),
                parent=body,
            )
        )
        parts.append(control("rudder", "rudder", "fin", side="right"))
        if not tailless:
            t_tail = family == "t_tail"
            # A child of the rotated fin uses fin-local coordinates and counter-rotation.
            parts.append(
                surface(
                    "tailplane",
                    "horizontal_tail",
                    0.21,
                    0.135,
                    0.085,
                    0.03,
                    (0.055, 0.16, 0) if t_tail else (0.75, 0, 0.02),
                    rotation=(-pi / 2, 0, 0) if t_tail else (0, 0, 0),
                    parent="fin" if t_tail else body,
                )
            )
            parts.append(control("elevator", "elevator", "tailplane"))

    parts.append(
        Equipment(
            kind="equipment",
            role="battery",
            id="battery",
            name="Battery",
            parent_id=body,
            pose=Pose(translation_m=(0.29, 0, 0.02)),
            mass_kg=0.12,
            dimensions_m=(0.075, 0.035, 0.025),
            capacity_c=5400,
            voltage_v=11.1,
        )
    )
    for i in range(settings.motor_count):
        y = (
            0
            if settings.motor_count == 1
            else 0.9 * (i / (settings.motor_count - 1) - 0.5)
        )
        x = 0.02 if settings.arrangement == "tractor" else 0.82
        if not has_body or settings.motor_count > 1:
            fraction = abs(y) / 0.6
            leading_edge = 0.24 + fraction * sweep
            chord = root + fraction * (tip - root)
            x = (
                leading_edge
                if settings.arrangement == "tractor"
                else leading_edge + chord
            )
        parts.append(
            Motor(
                kind="motor",
                id=f"motor-{i + 1}",
                name=f"Motor {i + 1}",
                parent_id=body,
                pose=Pose(translation_m=(x, y, 0.045)),
                arrangement=settings.arrangement,
                mass_kg=0.045,
                dimensions_m=(0.035, 0.03, 0.03),
            )
        )
    return Project(
        schema_version="1.0",
        project_id=uuid4(),
        name=settings.name,
        template_origin=family,
        display_units=settings.display_units,
        components=tuple(parts),
        materials=(Material(id="example-foam", name="Example foam", density_kg_m3=30),),
        airfoils=(
            Airfoil(id="naca2412", family="naca4", digits="2412"),
            Airfoil(id="naca0012", family="naca4", digits="0012"),
        ),
        flight_condition=FlightCondition(
            airspeed_m_s=12,
            density_kg_m3=1.225,
            temperature_k=288.15,
            dynamic_viscosity_pa_s=1.7894e-5,
            gravity_m_s2=9.80665,
        ),
    )
