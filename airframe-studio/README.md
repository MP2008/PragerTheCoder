# Airframe Studio

Airframe Studio is a parametric design application for model aircraft. This Phase 1 release gives the project file a working contract. Create an aircraft, edit its station geometry and components in JSON, and inspect its reference planforms from the command line or through FastAPI.

## Run the example

Use Python 3.11 or later. Run these commands from the directory containing this README. On Windows, activate the environment with `.venv\Scripts\activate`.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[test]"
python -m airframe validate examples/trainer.airframe.json
python -m airframe inspect examples/trainer.airframe.json
python -m unittest discover -s tests -v
```

The example main wing has a 1.2 m span, a 0.216 m² projected area, a 0.182963 m mean aerodynamic chord and a 6.66667 aspect ratio. The fin and tailplane each have their own local reference plane.

## Make and edit a design

```sh
python -m airframe new my-wing.json --name "Workshop wing" --template flying_wing --motors 2 --arrangement pusher
python -m airframe duplicate my-wing.json revised.json --name "Longer wing"
```

In `revised.json`, find the component with ID `main-wing`. Change the final station in `right` from `"outboard_m": 0.6` to `0.7`. The panel layout is mirrored, so this edit changes the overall span to 1.4 m. Inspect either file to compare the results.

```sh
python -m airframe validate revised.json
python -m airframe inspect revised.json --json
python -m airframe save revised.json normalized.json
```

`new` accepts conventional, delta, flying_wing, v_tail and t_tail templates. Select `--motors 0` for a glider or `--units imperial` for inch-based display. Stored dimensions and the machine-readable inspection report always use SI. Writes require `--force` to replace an existing file. A duplicate gets a new project UUID and preserves its internal component references.

## Use the API

```sh
python -m uvicorn airframe.api:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/docs` for the interactive API documentation. To inspect the supplied file from another terminal, run the following command.

```sh
curl --json @examples/trainer.airframe.json http://127.0.0.1:8765/v1/projects/inspect
```

| Method | Route | Result |
|---|---|---|
| GET | `/v1/templates` | Template names accepted by the project factory |
| POST | `/v1/projects` | New project from a name, template, display preference, motor count and arrangement |
| POST | `/v1/projects/validate` | Validated project JSON suitable for saving |
| POST | `/v1/projects/inspect` | Component counts and reference planforms in SI |
| GET | `/v1/project-schema` | JSON Schema generated from the domain model |

The service keeps each request independent. Save the returned document locally to retain a design. Invalid design inputs produce HTTP 422 with validation details. The CLI prints errors to standard error and returns exit code 2.

## Phase 1 review

| Implemented | Scheduled |
|---|---|
| Versioned files, five editable airframe templates, independent propulsion, component hierarchy, local poses, section inputs, material and airfoil references | 3D workspace, interactive parameter solving, advanced airfoil and control editing |
| Projected strip integrals, display conversions, validated JSON export and import | CAD solids, material volume and mass properties, aerodynamic and stability solvers, structures and optimization |

Engineering predictions and manufacturing exports become available as their phases pass the checks in the roadmap.

- [Architecture, data model and dependencies](docs/architecture.md)
- [Engineering assumptions and analytical references](docs/engineering-assumptions.md)
- [Nine-phase roadmap and acceptance criteria](docs/roadmap.md)
- [Phase 1 review and reproduction steps](docs/phase-1-review.md)
- [Example project](examples/trainer.airframe.json) and [version 1.0 JSON Schema](schema/project-1.0.schema.json)
