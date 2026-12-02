"""The persisted project contract. Validate identity and topology at its boundary."""

from collections.abc import Iterable
from typing import Literal, Self, TypeVar
from uuid import UUID

from pydantic import model_validator

from .components import Component, ControlSurface, LiftingSurface, Structure
from .planform import planform
from .types import Airfoil, FlightCondition, Material, Name, Record, Template, Units

T = TypeVar("T", Airfoil, Material, Component)


def index_by_id(items: Iterable[T], label: str) -> dict[str, T]:
    index = {}
    for item in items:
        if item.id in index:
            raise ValueError(f"duplicate {label} id '{item.id}'")
        index[item.id] = item
    return index


class Project(Record):
    schema_version: Literal["1.0"]
    project_id: UUID
    name: Name
    template_origin: Template | None
    display_units: Units
    airfoils: tuple[Airfoil, ...]
    materials: tuple[Material, ...]
    components: tuple[Component, ...]
    flight_condition: FlightCondition

    @model_validator(mode="after")
    def check_references(self) -> Self:
        parts = index_by_id(self.components, "component")
        profiles = index_by_id(self.airfoils, "airfoil")
        materials = index_by_id(self.materials, "material")
        for part in self.components:
            if part.parent_id is not None and part.parent_id not in parts:
                raise ValueError(
                    f"{part.id} refers to missing parent '{part.parent_id}'"
                )
            if isinstance(part, Structure) and part.material_id not in materials:
                raise ValueError(
                    f"{part.id} refers to missing material '{part.material_id}'"
                )
            if isinstance(part, LiftingSurface):
                for station in (*part.right, *(part.left or ())):
                    if station.airfoil_id not in profiles:
                        raise ValueError(
                            f"{part.id} refers to missing airfoil '{station.airfoil_id}'"
                        )
                planform(part)
            if isinstance(part, ControlSurface):
                owner = parts[part.parent_id]
                if owner.kind != "lifting_surface":
                    raise ValueError(f"{part.id} must belong to a lifting surface")
                if owner.layout == "single" and part.side != "right":
                    raise ValueError(
                        f"{part.id} extends beyond its single parent panel"
                    )

        finished = set()
        for part in self.components:
            path = set()
            current = part.id
            while current is not None and current not in finished:
                if current in path:
                    raise ValueError(
                        f"component hierarchy contains a cycle at '{current}'"
                    )
                path.add(current)
                current = parts[current].parent_id
            finished.update(path)
        return self
