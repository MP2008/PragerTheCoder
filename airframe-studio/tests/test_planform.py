import math
import unittest

from pydantic import ValidationError

from airframe.domain.components import LiftingSurface
from airframe.domain.planform import planform
from airframe.domain.units import from_si, to_si


def panel(stations):
    return [
        {"outboard_m": y, "chord_m": c, "leading_edge_x_m": x, "airfoil_id": "naca0012"}
        for y, c, x in stations
    ]


def surface(right, layout="mirrored", left=None):
    return LiftingSurface(
        kind="lifting_surface",
        role="main_wing",
        id="wing",
        name="Wing",
        material_id="foam",
        layout=layout,
        right=panel(right),
        left=None if left is None else panel(left),
    )


class PlanformTests(unittest.TestCase):
    def test_rectangular_reference(self):
        result = planform(surface([(0, 0.25, 0), (1, 0.25, 0)]))
        self.assertEqual(
            (
                result.span_m,
                result.area_m2,
                result.mean_aerodynamic_chord_m,
                result.aspect_ratio,
            ),
            (2, 0.5, 0.25, 8),
        )

    def test_trapezoidal_reference(self):
        # Independent conventional formula using taper ratio lambda.
        chord, taper, span = 0.4, 0.25, 1.6
        result = planform(surface([(0, chord, 0), (span / 2, chord * taper, 0.15)]))
        self.assertAlmostEqual(result.area_m2, span * chord * (1 + taper) / 2)
        self.assertAlmostEqual(
            result.mean_aerodynamic_chord_m,
            2 / 3 * chord * (1 + taper + taper**2) / (1 + taper),
        )

    def test_asymmetric_cranked_planform(self):
        # Right area = 1 + 3/4, left = 3/2. Integral c² dy = 1 + 7/12 + 7/6.
        result = planform(
            surface(
                [(0, 1, 0), (1, 1, 0.1), (2, 0.5, 0.2)],
                "independent",
                [(0, 1, 0), (2, 0.5, 0.5)],
            )
        )
        self.assertEqual(result.area_m2, 3.25)
        self.assertEqual(result.span_m, 4)
        self.assertAlmostEqual(
            result.mean_aerodynamic_chord_m, (1 + 7 / 12 + 7 / 6) / 3.25
        )
        self.assertAlmostEqual(result.aspect_ratio, 16 / 3.25)

    def test_single_panel(self):
        result = planform(surface([(0, 0.3, 0), (0.5, 0.3, 0)], "single"))
        self.assertEqual(result.span_m, 0.5)
        self.assertAlmostEqual(result.area_m2, 0.15)

    def test_unequal_half_spans(self):
        result = planform(
            surface([(0, 1, 0), (0.25, 1, 1)], "independent", [(0, 1, 0), (0.75, 1, 1)])
        )
        self.assertEqual(
            (result.span_m, result.area_m2, result.aspect_ratio), (1, 1, 1)
        )

    def test_inserting_collinear_station_preserves_metrics(self):
        two = planform(surface([(0, 0.4, 0), (1, 0.2, 0.3)]))
        three = planform(surface([(0, 0.4, 0), (0.5, 0.3, 0.15), (1, 0.2, 0.3)]))
        for field in type(two).model_fields:
            self.assertAlmostEqual(getattr(two, field), getattr(three, field))

    def test_sweep_rise_and_twist_do_not_change_reference_area(self):
        source = surface([(0, 0.5, 0), (1, 0.25, 0)])
        values = source.model_dump(mode="json")
        values["right"][1].update(
            leading_edge_x_m=0.3, leading_edge_z_m=0.2, twist_rad=0.1
        )
        self.assertEqual(
            planform(source), planform(LiftingSurface.model_validate(values))
        )

    def test_ambiguous_panel_layout_rejected(self):
        s = [(0, 0.2, 0), (1, 0.1, 0.1)]
        for layout, left in [
            ("mirrored", s),
            ("single", s),
            ("independent", None),
            ("independent", [(0, 0.3, 0), (1, 0.1, 0.1)]),
        ]:
            with (
                self.subTest(layout=layout, left=left),
                self.assertRaises(ValidationError),
            ):
                surface(s, layout, left)

    def test_invalid_stations_rejected(self):
        for stations in [
            [(0, 1, 0)],
            [(0.2, 1, 0), (1, 0.3, 0)],
            [(0, 1, 0), (0, 0.2, 0)],
            [(0, 1, 0), (1, 0, 0)],
            [(0, 1, 0), (2, 1, 0), (1, 1, 0)],
            [(0, 1, 0), (math.inf, 1, 0)],
        ]:
            with self.subTest(stations=stations), self.assertRaises(ValidationError):
                surface(stations)

    def test_unrepresentable_planform_rejected(self):
        for chord in (1e300, 1e-300):
            with (
                self.subTest(chord=chord),
                self.assertRaisesRegex(ValueError, "numeric range"),
            ):
                planform(surface([(0, chord, 0), (1, chord, 0)]))


class UnitTests(unittest.TestCase):
    def test_reference_conversions(self):
        self.assertEqual(to_si(1, "length", "imperial"), 0.0254)
        self.assertAlmostEqual(to_si(144, "area", "imperial"), 0.3048**2)
        self.assertEqual(to_si(1, "mass", "imperial"), 0.45359237)
        self.assertEqual(to_si(1, "speed", "imperial"), 0.44704)
        self.assertAlmostEqual(to_si(180, "angle", "metric"), math.pi)

    def test_round_trip(self):
        for system in ("metric", "imperial"):
            for dimension in ("length", "area", "mass", "speed", "angle"):
                with self.subTest(system=system, dimension=dimension):
                    displayed, symbol = from_si(1.234, dimension, system)
                    self.assertTrue(symbol)
                    self.assertAlmostEqual(to_si(displayed, dimension, system), 1.234)
