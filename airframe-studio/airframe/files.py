"""Versioned UTF-8 project files and atomic local persistence."""

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from .domain.project import Project


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member '{key}'")
        result[key] = value
    return result


def _finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("project numbers must be finite")
    return value


def parse_json(data: bytes) -> Any:
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_float=_finite_float,
            parse_constant=_finite_float,
        )
        if b"\\u" in data:
            # JSON escapes can decode to unpaired surrogates, even in a valid UTF-8 file.
            json.dumps(value, ensure_ascii=False).encode("utf-8")
        return value
    except RecursionError as exc:
        raise ValueError("JSON nesting exceeds parser depth") from exc


def load_project(path: Path) -> Project:
    return Project.model_validate(parse_json(path.read_bytes()))


def project_bytes(project: Project) -> bytes:
    return (project.model_dump_json(indent=2) + "\n").encode("utf-8")


def save_project(project: Project, path: Path, *, overwrite: bool = False) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            temporary.write(project_bytes(project))
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary.close()
            if overwrite:
                os.replace(temp_path, path)
            else:
                os.link(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def duplicate_project(project: Project, name: str) -> Project:
    fields = project.model_dump()
    fields.update(project_id=uuid4(), name=name)
    return Project.model_validate(fields)
