# Engineering assumptions

## Scope of the numbers

Phase 1 computes local projected span, planform area, geometric mean aerodynamic chord (MAC) and aspect ratio. These are exact integrals for the stored piecewise-linear reference planform, evaluated in binary floating point. Example material, mass, placement and operating values are editable inputs. The starter layouts have no measured flight envelope or construction validation.

## Coordinates, stations and units

Use a right-handed design frame with x aft, y toward the right wing and z up. Template aircraft use a forward longitudinal datum. Each component has a translation expressed in its parent frame and a local orientation in radians. With column vectors, the placement convention is `p_parent = t + Rz(rz) Ry(ry) Rx(rx) p_local`. Compose parent poses outward from the root. A fin rotated by +π/2 about x maps local positive y upward. T-tail mounting coordinates are stored in the fin frame. The nominal local motor thrust axis points along −x for either arrangement.

Wing stations use positive outboard distance along local y on either panel. A left panel maps the distance to negative local y. Leading-edge x increases aft and leading-edge z increases upward. Chord is the positive length of the reference chord before twist, along local x. Positive twist about local y raises the leading edge relative to the trailing edge. Tip washout has a lower incidence than the root. Panel rise, sweep and twist can change eventual surface shape while preserving this reference planform. A tilted fin has a local fin reference area. Summing fin, tail and wing areas would not give the aircraft wing reference area.

Dimensioned JSON fields name their SI quantities. Length uses m, angle rad, mass kg, force N, power W, pressure Pa, viscosity Pa·s and charge C. A 1500 mAh pack holds 5400 C at its nominal rating. Absolute temperature uses K. Editable density, temperature, altitude and viscosity describe a user-specified condition. The example uses nominal sea-level values. Phase 1 has no coupled atmosphere model.

Display converters use 0.0254 m per inch, its square for area, 0.45359237 kg per pound of mass, 0.44704 m/s per mph and π/180 rad per degree. Presentation changes leave stored inputs in SI.

## Reference planform equations

For adjacent stations with projected separation Δy and end chords c₀, c₁, the chord varies linearly over the interval. Its integrated area and second chord integral are

```text
Sᵢ = Δy (c₀ + c₁) / 2
Jᵢ = Δy (c₀² + c₀ c₁ + c₁²) / 3
```

Sum across both modeled halves, doubling the right-half contributions for a mirrored surface. For a single panel, use its one contribution. The resulting quantities are

```text
b   = sum of panel outboard extents
S   = Σ Sᵢ
MAC = Σ Jᵢ / S
AR  = b² / S
```

Strictly increasing outboard coordinates and positive chords are required. A delta template uses a finite tip chord. Sharp zero-chord tips and curved or non-monotone panel boundaries need a later geometry representation. Calculations outside representable floating-point range raise an error. Wetted area, dihedral-corrected skin area, deformed shape and aerodynamic loading require additional geometry or flow models.

## Analytical checks

| Case | Analytical result | Purpose |
|---|---|---|
| Rectangular full wing, b = 2 m, c = 0.25 m | S = 0.5 m², MAC = 0.25 m, AR = 8 | SI dimensions and symmetry |
| Single trapezoid per half, b = 1.6 m, root = 0.4 m, tip = 0.1 m | S = 0.4 m², MAC = 0.28 m, AR = 6.4 | Compare strip integrals with MAC = (2/3)cᵣ(1 + λ + λ²)/(1 + λ), λ = cₜ/cᵣ |
| Split a linear panel at its midpoint | Identical span, area, MAC and AR to floating-point tolerance | Subdivision invariance |
| Cranked right wing and a differently tapered left wing | S = 3.25 m², MAC = 2.75/3.25 m | Area weighting for asymmetric planforms |
| Sample trainer, b = 1.2 m and chords 0.22/0.14 m | S = 0.216 m², MAC ≈ 0.182962963 m, AR ≈ 6.6666667 | File-to-API reference |

## Availability of engineering results

NACA 4-digit records identify sections. Section coordinates, pressure distributions and polar data arrive in later phases. An equipment mass or a material density is an input. Total mass, shell volume, inertia, CG, neutral point, trim, stability and performance are unavailable in Phase 1. A shell thickness is stored as design intent. Fit and solid validity require a successful geometry operation. Static motor thrust is a separate field from the future airspeed-dependent performance curve.

For aerodynamic work, Phase 6 must record coefficient sources, Reynolds-number coverage and flight-condition assumptions alongside every result. Phase 7 must distinguish solver convergence from validation against reference data and classify near-stall or out-of-range results. Phase 9 must linearize a defined trimmed state before reporting dynamic modes. Static margin by itself cannot establish dynamic stability.
