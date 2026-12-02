# Phase 1 review

The delivered increment is the project model, persistence layer, reference planform calculations, CLI and HTTP contract. The next decision is acceptance of these inputs and conventions for the 3D workspace.

## Verification record

The 39 automated tests passed on Python 3.12.14 in the supplied environment and in a fresh virtual environment installed from the package declaration. The fresh installation resolved Pydantic 2.14.4, FastAPI 0.165.0, HTTPX 0.29.0 and Uvicorn 0.55.0. A separate process check started Uvicorn, queried its OpenAPI document, posted the example project and compared its entire inspection result to the installed CLI output.

| Reviewed behavior | Evidence |
|---|---|
| Independent template and propulsion choices | All five families pass JSON round trips with 0, 1, 2 and 4 motors and both arrangements, covering 40 combinations. Twin and multiple motors have symmetric lateral placement. |
| Geometry and units | Exact rectangle, trapezoidal MAC identity, nonuniform and asymmetric panels, a single fin panel, station subdivision, SI/display round trips and numeric-range errors. |
| Referential integrity | Rejects missing catalogue entries, disconnected parent references, cycles, duplicate IDs, incompatible control ownership, invalid travel and unordered stations. |
| Persistence | UTF-8 round trips, no-clobber creation, explicit replacement, collision between concurrent creators and fault-injected replacement failure. Duplicating a project retains its local references and changes the project UUID. |
| Public interfaces | CLI creation and editing workflow, generated schema matched to its snapshot, example validated against JSON Schema, HTTP validation and structured engineering results. Invalid JSON numbers and duplicate members are rejected at the boundary. |

## Reproduce the review

Run the setup in the [README](../README.md), then run the following commands from the source directory.

```sh
python -m unittest discover -s tests -v
python -m airframe inspect examples/trainer.airframe.json --json
```

The main wing should report span 1.2 m, area 0.216 m², MAC 0.182962962962963 m and aspect ratio 6.666666666666666. In a copy of the example, increase its tip station's outboard coordinate from 0.6 to 0.7 m. Its area becomes 0.252 m² and its span becomes 1.4 m. Its root and tip chords are unchanged, so its MAC remains constant. To check rejection behavior, remove the referenced `naca2412` airfoil from that copy and run `validate`. The CLI reports the broken reference and exits with status 2.

## Decisions for review

- The aircraft frame uses x aft, y right and z up. A component pose is relative to its parent. Yaw, pitch and roll interpretations in a future dynamics module will need an explicit transformation into its chosen flight-mechanics frame.
- Ordered section stations own the geometry. Every lifting surface reports a local projected planform. An editor may solve for station changes when a user targets a derived measurement.
- Project JSON is the persistence boundary. A user can take the entire model between the CLI and the service. Project creation uses a single arrangement for its initial motors. Each resulting motor is editable independently. The template generator accepts 0–32 motors per request.
- Geometry and catalogue validation establish consistency of the design inputs. The example's flight suitability, structural strength and printable solids require evidence from later phases. The roadmap specifies those checks.

Phase 1 is ready for user review. Phase 2 remains pending acceptance.
