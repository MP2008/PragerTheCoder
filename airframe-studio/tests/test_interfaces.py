import contextlib
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from jsonschema import Draft202012Validator

from airframe.api import app
from airframe.cli import main
from airframe.domain.project import Project
from airframe.files import load_project, parse_json, project_bytes, save_project
from airframe.templates import NewProject, create_project

ROOT = Path(__file__).resolve().parents[1]


class ProjectFileTests(unittest.TestCase):
    def test_checked_in_schema_and_example(self):
        schema = json.loads(
            (ROOT / "schema/project-1.0.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema, Project.model_json_schema())
        Draft202012Validator.check_schema(schema)
        example = load_project(ROOT / "examples/trainer.airframe.json")
        Draft202012Validator(schema).validate(example.model_dump(mode="json"))

    def test_atomic_save_round_trip_and_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "design.json"
            first = create_project(NewProject(name="Möwe"))
            second = create_project(NewProject(name="Second"))
            save_project(first, path)
            with self.assertRaises(FileExistsError):
                save_project(second, path)
            self.assertEqual(load_project(path), first)
            save_project(second, path, overwrite=True)
            self.assertEqual(load_project(path), second)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_interrupted_commit_keeps_prior_document_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "design.json"
            initial = create_project(NewProject())
            save_project(initial, path)
            with (
                patch(
                    "airframe.files.os.replace",
                    side_effect=OSError("write unavailable"),
                ),
                self.assertRaises(OSError),
            ):
                save_project(create_project(NewProject()), path, overwrite=True)
            self.assertEqual(load_project(path), initial)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_two_creators_cannot_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "design.json"
            designs = [create_project(NewProject(name=str(n))) for n in range(2)]

            def attempt(doc):
                try:
                    save_project(doc, path)
                    return True
                except FileExistsError:
                    return False

            with ThreadPoolExecutor(max_workers=2) as worker:
                won = list(worker.map(attempt, designs))
            self.assertEqual(won.count(True), 1)
            self.assertEqual(load_project(path), designs[won.index(True)])

    def test_strict_json(self):
        for raw in [
            b'{"name":"a","name":"b"}',
            b'{"value":NaN}',
            b'{"nested":{"a":1,"a":2}}',
            b'{"value":Infinity}',
            b'{"value":1e900}',
            b"\xff",
        ]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_json(raw)

    def test_cli_file_workflow(self):
        with tempfile.TemporaryDirectory() as directory:
            src, dst = [
                str(Path(directory) / name) for name in ("one.json", "two.json")
            ]
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                self.assertEqual(
                    main(["new", src, "--name", "Bench", "--units", "imperial"]), 0
                )
                self.assertEqual(main(["validate", src]), 0)
                self.assertEqual(main(["inspect", src]), 0)
                self.assertIn("in²", output.getvalue())
                self.assertEqual(main(["new", src, "--name", "Overwrite"]), 2)
                self.assertEqual(main(["save", src, dst]), 0)
                self.assertEqual(load_project(Path(src)), load_project(Path(dst)))
                self.assertEqual(
                    main(["duplicate", src, dst, "--name", "Clone", "--force"]), 0
                )
                self.assertNotEqual(
                    load_project(Path(src)).project_id,
                    load_project(Path(dst)).project_id,
                )
                self.assertEqual(
                    main(["validate", str(Path(directory) / "missing")]), 2
                )
            with contextlib.redirect_stdout(io.StringIO()) as data:
                self.assertEqual(main(["inspect", src, "--json"]), 0)
            self.assertAlmostEqual(
                json.loads(data.getvalue())["lifting_surfaces"][0]["planform_si"][
                    "span_m"
                ],
                1.2,
            )


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_template_validate_edit_and_inspect(self):
        self.assertEqual(len((await self.client.get("/v1/templates")).json()), 5)
        created = await self.client.post(
            "/v1/projects", json={"template": "v_tail", "motor_count": 2}
        )
        self.assertEqual(created.status_code, 201)
        doc = created.json()
        self.assertEqual(
            doc, (await self.client.post("/v1/projects/validate", json=doc)).json()
        )
        wing = next(c for c in doc["components"] if c["id"] == "main-wing")
        wing["right"][1]["outboard_m"] = 0.7
        inspected = await self.client.post("/v1/projects/inspect", json=doc)
        self.assertEqual(inspected.status_code, 200)
        result = inspected.json()
        self.assertEqual(result["motor_count"], 2)
        self.assertAlmostEqual(
            result["lifting_surfaces"][0]["planform_si"]["span_m"], 1.4
        )
        self.assertNotIn(
            "planform_si",
            (await self.client.post("/v1/projects/validate", json=doc)).text,
        )

    async def test_api_rejects_invalid_graph_with_detail(self):
        original = create_project(NewProject()).model_dump(mode="json")
        original["components"][0]["parent_id"] = "missing"
        response = await self.client.post("/v1/projects/inspect", json=original)
        self.assertEqual(response.status_code, 422)
        self.assertIn("missing parent", response.text)

    async def test_api_rejects_nonfinite_and_duplicate_json(self):
        for raw in (
            b'{"motor_count":1,"motor_count":2}',
            b'{"motor_count":1e999}',
            b'{"motor_count":NaN}',
        ):
            response = await self.client.post(
                "/v1/projects",
                content=raw,
                headers={"Content-Type": "application/json"},
            )
            with self.subTest(raw=raw):
                self.assertEqual(response.status_code, 422)

    async def test_creation_rejects_invalid_motor_requests(self):
        for count in (True, 1.5, "4", -1, 33):
            with self.subTest(count=count):
                self.assertEqual(
                    (
                        await self.client.post(
                            "/v1/projects", json={"motor_count": count}
                        )
                    ).status_code,
                    422,
                )

    async def test_escaped_unicode_names(self):
        for raw, status in [
            (rb'{"name":"M\u00f6we"}', 201),
            (rb'{"name":"\ud83d\udee9"}', 201),
            (rb'{"name":"\udfff"}', 422),
        ]:
            with self.subTest(raw=raw):
                response = await self.client.post(
                    "/v1/projects",
                    content=raw,
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(response.status_code, status)

    async def test_api_schema_and_local_file_are_interoperable(self):
        response = await self.client.get("/v1/project-schema")
        self.assertEqual(response.json(), Project.model_json_schema())
        project = load_project(ROOT / "examples/trainer.airframe.json")
        response = await self.client.post(
            "/v1/projects/validate",
            content=project_bytes(project),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Project.model_validate(response.json()), project)
        self.assertEqual((await self.client.get("/docs")).status_code, 200)
