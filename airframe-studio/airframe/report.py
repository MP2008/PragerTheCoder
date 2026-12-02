"""Read-only projections consumed by the API and the CLI."""

from typing import Literal

from .domain.components import LiftingSurface
from .domain.planform import Planform, planform
from .domain.project import Project
from .domain.types import Record, Units
from .domain.units import from_si


class SurfaceReport(Record):
    component_id: str
    name: str
    planform_si: Planform


class Inspection(Record):
    project_name: str
    component_count: int
    motor_count: int
    method: Literal["piecewise_linear_projected_planform"] = (
        "piecewise_linear_projected_planform"
    )
    lifting_surfaces: tuple[SurfaceReport, ...]


def inspect_project(project: Project) -> Inspection:
    return Inspection(
        project_name=project.name,
        component_count=len(project.components),
        motor_count=sum(c.kind == "motor" for c in project.components),
        lifting_surfaces=tuple(
            SurfaceReport(
                component_id=part.id, name=part.name, planform_si=planform(part)
            )
            for part in project.components
            if isinstance(part, LiftingSurface)
        ),
    )


def format_report(report: Inspection, units: Units) -> str:
    lines = [
        report.project_name,
        f"Components {report.component_count}  |  Motors {report.motor_count}",
        "Local projected reference planforms",
    ]
    for surface in report.lifting_surfaces:
        p = surface.planform_si
        span, length_unit = from_si(p.span_m, "length", units)
        area, area_unit = from_si(p.area_m2, "area", units)
        mac, _ = from_si(p.mean_aerodynamic_chord_m, "length", units)
        lines.append(
            f"  {surface.name}  |  span {span:.6g} {length_unit}  |  "
            f"area {area:.6g} {area_unit}  |  MAC {mac:.6g} {length_unit}  |  "
            f"AR {p.aspect_ratio:.6g}"
        )
    return "\n".join(lines)
