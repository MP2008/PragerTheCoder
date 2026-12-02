import unittest
from math import pi
from typing import get_args

from pydantic import ValidationError

from airframe.domain.components import LiftingSurface, Motor
from airframe.domain.project import Project
from airframe.domain.types import Airfoil, Template
from airframe.files import duplicate_project
from airframe.report import inspect_project
from airframe.templates import NewProject, create_project


def raw():
    return create_project(NewProject()).model_dump(mode="json")


def part(data, identifier):
    return next(c for c in data["components"] if c["id"] == identifier)


class ProjectTests(unittest.TestCase):
    def test_templates_and_propulsion_are_independent(self):
        expected_roles = {
            "conventional": {"main_wing", "horizontal_tail", "vertical_tail"},
            "t_tail": {"main_wing", "horizontal_tail", "vertical_tail"},
            "v_tail": {"main_wing", "v_tail"},
            "flying_wing": {"main_wing"},
            "delta": {"main_wing", "vertical_tail"},
        }
        for family in get_args(Template):
            for count in (0, 1, 2, 4):
                for arrangement in ("tractor", "pusher"):
                    with self.subTest(
                        family=family, count=count, arrangement=arrangement
                    ):
                        doc = create_project(
                            NewProject(
                                template=family,
                                motor_count=count,
                                arrangement=arrangement,
                            )
                        )
                        motors = [m for m in doc.components if isinstance(m, Motor)]
                        self.assertEqual(len(motors), count)
                        self.assertTrue(
                            all(m.arrangement == arrangement for m in motors)
                        )
                        self.assertAlmostEqual(
                            sum(m.pose.translation_m[1] for m in motors), 0
                        )
                        self.assertEqual(
                            {
                                m.role
                                for m in doc.components
                                if isinstance(m, LiftingSurface)
                            },
                            expected_roles[family],
                        )
                        self.assertEqual(
                            Project.model_validate_json(doc.model_dump_json()), doc
                        )

    def test_t_tail_mount_is_defined_in_fin_frame(self):
        doc = create_project(NewProject(template="t_tail")).model_dump(mode="json")
        tail, fin = part(doc, "tailplane"), part(doc, "fin")
        self.assertEqual(tail["parent_id"], "fin")
        self.assertEqual(
            tail["pose"]["translation_m"][1], fin["right"][-1]["outboard_m"]
        )
        self.assertEqual(fin["pose"]["rotation_rad"][0], pi / 2)
        self.assertEqual(tail["pose"]["rotation_rad"][0], -pi / 2)

    def test_component_order_is_irrelevant(self):
        doc = raw()
        first = Project.model_validate(doc)
        doc["components"].reverse()
        second = Project.model_validate(doc)
        self.assertEqual(
            {
                r.component_id: r.planform_si
                for r in inspect_project(first).lifting_surfaces
            },
            {
                r.component_id: r.planform_si
                for r in inspect_project(second).lifting_surfaces
            },
        )

    def test_validated_edit_recomputes_metrics(self):
        doc = raw()
        wing = part(doc, "main-wing")
        wing["right"][-1]["outboard_m"] *= 2
        wing["pose"]["rotation_rad"][2] = 0.5
        p = Project.model_validate(doc)
        self.assertAlmostEqual(
            inspect_project(p).lifting_surfaces[0].planform_si.area_m2, 0.432
        )

    def test_dangling_references(self):
        for identifier, field in [
            ("battery", "parent_id"),
            ("main-wing", "material_id"),
        ]:
            doc = raw()
            part(doc, identifier)[field] = "missing"
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValidationError, "missing"),
            ):
                Project.model_validate(doc)
        doc = raw()
        part(doc, "fin")["right"][0]["airfoil_id"] = "deleted-profile"
        with self.assertRaisesRegex(ValidationError, "deleted-profile"):
            Project.model_validate(doc)

    def test_identity_uniqueness(self):
        for group in ["airfoils", "materials", "components"]:
            doc = raw()
            doc[group].append(doc[group][0])
            with (
                self.subTest(group=group),
                self.assertRaisesRegex(ValidationError, "duplicate"),
            ):
                Project.model_validate(doc)

    def test_parent_cycles(self):
        for parent in ("fuselage", "main-wing"):
            doc = raw()
            part(doc, "fuselage")["parent_id"] = parent
            with (
                self.subTest(parent=parent),
                self.assertRaisesRegex(ValidationError, "cycle"),
            ):
                Project.model_validate(doc)

    def test_version_required_and_future_versions_rejected(self):
        doc = raw()
        del doc["schema_version"]
        with self.assertRaises(ValidationError):
            Project.model_validate(doc)
        doc["schema_version"] = "2.0"
        with self.assertRaises(ValidationError):
            Project.model_validate(doc)

    def test_unknown_and_derived_inputs_rejected(self):
        doc = raw()
        part(doc, "main-wing")["area_m2"] = 0.9
        with self.assertRaisesRegex(ValidationError, "extra_forbidden"):
            Project.model_validate(doc)

    def test_controls_must_fit_owner_and_travel(self):
        for identifier, change in [
            ("aileron", {"parent_id": "battery"}),
            ("rudder", {"side": "both"}),
            ("aileron", {"span_end": 0.1}),
            ("elevator", {"deflection_rad": 0.8}),
        ]:
            doc = raw()
            part(doc, identifier).update(change)
            with self.subTest(change=change), self.assertRaises(ValidationError):
                Project.model_validate(doc)

    def test_fuselage_and_shell_dimensions(self):
        for mode in ("circle", "stations", "shell"):
            doc = raw()
            body = part(doc, "fuselage")
            if mode == "circle":
                body["section"] = "circle"
            elif mode == "shell":
                body["construction"] = {"kind": "shell", "wall_m": 0}
            else:
                body["stations"][1]["x_m"] = 0
            with self.subTest(mode=mode), self.assertRaises(ValidationError):
                Project.model_validate(doc)

    def test_invalid_airfoil_identifiers(self):
        for digits in ("0000", "2012", "0412", "2x12", "12345"):
            with self.subTest(digits=digits), self.assertRaises(ValidationError):
                Airfoil(id="foil", family="naca4", digits=digits)

    def test_finitedness_and_types(self):
        for value in ("10.4", True, float("nan"), float("inf"), -1):
            doc = raw()
            doc["flight_condition"]["airspeed_m_s"] = value
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Project.model_validate(doc)

    def test_duplicate_keeps_local_links_and_gives_new_identity(self):
        source = create_project(NewProject())
        copy = duplicate_project(source, "Other design")
        self.assertNotEqual(source.project_id, copy.project_id)
        self.assertEqual(source.components, copy.components)
        self.assertEqual(copy.name, "Other design")
        self.assertNotEqual(source.name, copy.name)

    def test_frozen_validated_project(self):
        source = create_project(NewProject())
        with self.assertRaises(ValidationError):
            source.components[0].name = "Unexpected mutation"
