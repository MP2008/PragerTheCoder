import argparse
import json
import sys
from pathlib import Path
from typing import get_args

from .domain.project import Project
from .domain.types import Arrangement, Template, Units
from .files import duplicate_project, load_project, save_project
from .report import format_report, inspect_project
from .templates import NewProject, create_project


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="airframe", description="RC aircraft project tools"
    )
    sub = root.add_subparsers(dest="command", required=True)
    create = sub.add_parser("new", help="create a design from an editable template")
    create.add_argument("--name", required=True)
    create.add_argument(
        "--template", choices=get_args(Template), default="conventional"
    )
    create.add_argument("--motors", type=int, default=1)
    create.add_argument(
        "--arrangement", choices=get_args(Arrangement), default="tractor"
    )
    create.add_argument("--units", choices=get_args(Units), default="metric")
    commands = {}
    for name, help_text in [
        ("validate", "check the complete project"),
        ("inspect", "compute local reference planforms"),
        ("save", "validate and write a normalized copy"),
        ("duplicate", "copy the project with a new identity"),
    ]:
        commands[name] = sub.add_parser(name, help=help_text)
        commands[name].add_argument("file", type=Path)
    commands["inspect"].add_argument(
        "--json", action="store_true", help="emit SI results as JSON"
    )
    commands["duplicate"].add_argument("--name", required=True)
    for cmd in (create, commands["save"], commands["duplicate"]):
        cmd.add_argument("output", type=Path)
        cmd.add_argument("--force", action="store_true", help="replace existing output")
    sub.add_parser("schema", help="print JSON Schema for project files")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "schema":
            print(json.dumps(Project.model_json_schema(), indent=2, ensure_ascii=False))
            return 0
        if args.command == "new":
            project = create_project(
                NewProject(
                    name=args.name,
                    template=args.template,
                    motor_count=args.motors,
                    arrangement=args.arrangement,
                    display_units=args.units,
                )
            )
        else:
            project = load_project(args.file)
        if args.command == "validate":
            print(
                f"Valid project {project.project_id} (schema {project.schema_version})"
            )
        elif args.command == "inspect":
            report = inspect_project(project)
            print(
                report.model_dump_json(indent=2)
                if args.json
                else format_report(report, project.display_units)
            )
        else:
            if args.command == "duplicate":
                project = duplicate_project(project, args.name)
            save_project(project, args.output, overwrite=args.force)
            print(f"Saved {args.output}")
    except FileExistsError:
        print(
            f"Output already exists at {args.output}. Use --force to replace it.",
            file=sys.stderr,
        )
        return 2
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0
