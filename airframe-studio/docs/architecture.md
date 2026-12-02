# Architecture and project contract

## Starting point

The supplied workspace contained the design brief and no application checkout. Phase 1 establishes a Python package with a CLI and a stateless HTTP service. Each later consumer must accept the same validated project document.

## Module boundaries

```text
airframe/
  domain/
    types.py           Shared quantities, units preference, pose, material, airfoil and flight condition
    components.py      Tagged union of geometry, equipment, motor and control inputs
    project.py         Version, identity, cross-references and component hierarchy
    planform.py        Pure reference geometry from station inputs
    units.py           Display conversions at the boundary
  templates.py         Five template layouts with independent propulsion settings
  files.py             UTF-8 JSON codec, atomic writes, duplication
  report.py            Derived inspection report and human-readable formatting
  cli.py               Local file workflows
  api.py               FastAPI adapter and generated OpenAPI
examples/              Editable reference project
schema/                Generated snapshot of the JSON contract
tests/                 Numerical, contract, persistence, CLI and HTTP tests
docs/                  Architecture, assumptions, roadmap and phase reviews
```

Proposed directories for later increments are `web/` for the React and TypeScript editor, `web/src/viewport/` for Three.js, `airframe/geometry/` for section evaluation, tessellation and solid construction, and `airframe/exports/` for file encoders. Separate modules under `airframe/analysis/` will own mass, aerodynamics, stability, structural analysis and optimization. The rendering layer consumes tessellations and poses. Engineering solvers consume validated geometry and properties directly.

## Document ownership and edits

A project file is one UTF-8 JSON object. `Project` defines its shape and cross-field rules. Both entry points build the same immutable model. Future editor types should be generated from the schema and edits submitted as complete candidate snapshots. An accepted snapshot replaces the prior one and can become an undo checkpoint. Derived reports, geometry caches and meshes have separate lifetimes.

| Field or record | Meaning and invariants |
|---|---|
| `schema_version`, `project_id`, `name` | Required format version, project UUID and editable display name |
| `template_origin`, `display_units` | Optional provenance (null for a scratch design) and metric or imperial presentation preference. Both keys are present in every file. Changing provenance does not regenerate geometry. |
| `airfoils[]`, `materials[]` | Per-project catalogues with stable local IDs. Phase 1 supports NACA 4-digit identifiers, density and optional elastic and shear moduli. Components reference catalogue entries. |
| `components[]` | Tagged records with independent IDs, names, optional parents and local poses. Roots share the project datum. Parents may appear later in the array. Structural parts can share one material or reference different materials. |
| `lifting_surface` | A role, material, solid or shell construction, layout and ordered panel stations. Stations own outboard position, leading-edge offsets, chord, twist and airfoil ID. |
| `fuselage` | Elliptical, circular or rectangular sections defined by axial position, width, height and vertical center. Stations start at zero and advance along local x. |
| `control` | A lifting-surface parent, side, role, normalized span interval, trailing chord fraction, hinge clearance, travel limits and current command. Single-panel surfaces use the right side entry. |
| `equipment`, `motor` | Mass, box dimensions and pose. Batteries may specify charge and voltage. Each motor owns its arrangement and optional static thrust, shaft power and propeller data. Missing measurements are null. |
| `flight_condition` | Free-stream speed, angles, altitude, density, temperature, dynamic viscosity and gravity. These are operating inputs for future solvers. |

Each ID is unique within its catalogue. Every reference must resolve and the complete parent graph must be acyclic. Frozen records and tuples prevent an in-process edit from bypassing whole-project validation. To remove a referenced part, reassign or remove its dependents within the same candidate snapshot. Array order carries meaning for stations and remains free for component hierarchy traversal.

## Independent and derived geometry

A station edit is the fundamental operation in version 1.0. Mirrored layouts store only the right side. Independent halves may have different station counts, spans and chords but share a root section. A single layout describes one positive-outboard panel, as used for a fin. Each station interval has positive projected width and chord. Span, area, aspect ratio and mean aerodynamic chord are read-only report fields. The validator rejects these fields if supplied as input. In Phase 3, a user editing a derived target will choose which independent dimension may change. An unsatisfiable or underdetermined constraint must be reported before committing the edit.

## Persistence and compatibility

Read the version and validate the complete input. Version 1.0 rejects unknown versions, unknown fields, repeated JSON keys, non-finite numbers, invalid topologies and missing references. The runtime validator covers ordering, graph rules and other relationships beyond JSON Schema. The schema snapshot is compared with generated output in the test suite. A future version that changes meaning must provide explicit migration code and round-trip fixtures for all retained versions.

The CLI stages writes in the destination directory and flushes file contents before committing. New destinations use a no-clobber hard link. Explicit replacements use atomic rename. This requires a filesystem that supports the selected operation. Forced concurrent replacements use last-successful-write semantics. The HTTP service has no server-side file paths or project database. A client can download the validated document.

## Dependencies

| Phase | Proposed dependencies | Responsibility |
|---|---|---|
| 1 | Python 3.11+, Pydantic 2, FastAPI, Uvicorn | Domain validation, JSON Schema, typed HTTP service and local server |
| 1 tests | Python unittest, HTTPX, jsonschema | Numerical and transaction checks, HTTP boundary, Draft 2020-12 schema validation |
| 2–3 | React, TypeScript, Three.js, generated API types | Editor state, viewport, selection, view controls and interactive editing |
| 4 | CadQuery with OpenCascade, 3MF encoder where supported | B-rep geometry, tolerances, meshing and exchange formats |
| 5–6 | NumPy and Plotly | Mass-property aggregation, analytical estimates and plotted results |
| 7–9 | SciPy, AeroSandbox and/or XFOIL | Linear systems, airfoil polars, trim, stability, numerical optimization and integration |

Exact Phase 1 installation constraints are in `pyproject.toml`. Later packages will be introduced with a reproducible solver or geometry fixture. Their adapters must report implementation, version, units, convergence and applicability. Planned analysis jobs should carry a model revision and operating-condition identifier so the editor can discard stale asynchronous results.
