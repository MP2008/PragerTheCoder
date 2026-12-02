"""Stateless API. The client owns the project file."""

from typing import get_args

from fastapi import Depends, FastAPI, HTTPException, Request

from .domain.project import Project
from .domain.types import Template
from .files import parse_json
from .report import Inspection, inspect_project
from .templates import NewProject, create_project


async def require_strict_json(request: Request) -> None:
    # Also enforce the file codec's duplicate-key and finite-number rules at the HTTP boundary.
    if request.method == "POST":
        try:
            parse_json(await request.body())
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error


app = FastAPI(
    title="Airframe Studio",
    version="0.1.0",
    description="Phase 1 project validation, templates and reference planforms.",
    dependencies=[Depends(require_strict_json)],
)


@app.get("/v1/templates")
def templates() -> list[str]:
    return list(get_args(Template))


@app.get("/v1/project-schema")
def project_schema() -> dict:
    return Project.model_json_schema()


@app.post("/v1/projects", status_code=201)
def new_project(settings: NewProject) -> Project:
    return create_project(settings)


@app.post("/v1/projects/validate")
def validate_project(project: Project) -> Project:
    return project


@app.post("/v1/projects/inspect")
def inspect(project: Project) -> Inspection:
    return inspect_project(project)
