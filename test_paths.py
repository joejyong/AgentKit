"""Run with python -B kit-dist/test_paths.py. Uses only an isolated temporary folder."""

import contextlib
import copy
import io
import json
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from Shared.Modules.Unreal import paths


GUIDE = Path(paths.__file__).with_name("Paths.md").read_text(encoding="utf-8")
EXAMPLE, ROUTES = [json.loads(block.split("\n```", 1)[0]) for block in GUIDE.split("```json\n")[1:]]


class PathTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.plan = self.root / "QA" / "Preview.json"
        self.plan.parent.mkdir()
        self.data = copy.deepcopy(EXAMPLE)

    def check(self, code, name="QA/Preview.json", raw=None):
        self.plan.write_text(raw if raw is not None else json.dumps(self.data), encoding="utf-8-sig")
        before = self.plan.read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(paths.run(self.root, [name, "--json"]), code)
        result = json.loads(out.getvalue())
        self.assertIs(result["valid"], code == 0)
        self.assertIs(result["executed"], False)
        self.assertEqual(self.plan.read_bytes(), before)
        return result

    def test_documented_plan_is_repeatable(self):
        first = self.check(0)
        self.assertEqual(first, self.check(0))
        self.assertEqual((first["golden"], first["focused"], first["checkpoints"]), (1, 1, 4))
        self.assertEqual(set(self.root.rglob("*")), {self.plan, self.plan.parent})

    def test_single_focused_path(self):
        self.data["paths"].pop(0)
        self.assertEqual(self.check(0)["golden"], 0)

    def navigation(self):
        self.data = copy.deepcopy({**EXAMPLE, **ROUTES})
        return self.data["navigation"]

    def test_documented_navigation_and_checkpoint_links(self):
        nav = self.navigation()
        visit = self.data["paths"][0]
        visit["checkpoints"][1]["edge"] = "select"
        visit["reset"]["edge"] = "home"
        nav["states"][2]["returnTo"] = "Welcome"  # Two steps via confirmation.
        self.check(0)
        visit["reset"]["edge"] = "send"
        self.assertIn("reset.edge", self.check(1)["error"])
        visit["reset"]["edge"] = "home"
        visit["checkpoints"][1]["edge"] = "missing"
        self.assertIn("checkpoints[1].edge", self.check(1)["error"])

    def test_missing_destinations_and_invalid_hierarchy(self):
        for collection, position, field in [
            ("states", 2, "parent"), ("states", 3, "returnTo"),
            ("edges", 0, "source"), ("edges", 1, "destination"), ("edges", -1, "destination"),
        ]:
            with self.subTest(field=field):
                self.navigation()[collection][position][field] = "missing"
                self.assertIn(field, self.check(1)["error"])
        self.navigation()["start"] = "missing"
        self.assertIn("start", self.check(1)["error"])
        self.navigation()["states"][1]["parent"] = "sample"
        self.assertIn("parent cycle", self.check(1)["error"])

    def test_parent_does_not_create_a_route(self):
        nav = self.navigation()
        nav["edges"][1]["enabled"] = False
        self.assertIn("sample is unreachable", self.check(1)["error"])

    def test_return_routes_are_explicit(self):
        nav = self.navigation()
        nav["edges"][3]["enabled"] = False
        self.assertIn("returnTo", self.check(1)["error"])
        del nav["states"][3]["returnTo"]
        self.data["paths"].pop(0)
        self.check(0)  # One way, focused only.

    def test_deferred_state_and_action(self):
        nav = self.navigation()
        nav["edges"][-1]["enabled"] = True
        del nav["edges"][-1]["deferred"]
        self.assertIn("deferred", self.check(1)["error"])
        self.navigation()["edges"][0]["deferred"] = True
        self.assertIn("deferred", self.check(1)["error"])
        self.navigation()["start"] = "share"
        self.assertIn("deferred", self.check(1)["error"])

    def test_invalid_navigation_fields(self):
        for collection, field, value in [
            ("states", "id", "Palette"), ("states", "status", True), ("edges", "id", "HOME"),
            ("edges", "enabled", 1), ("edges", "action", ""), ("edges", "deferred", "false"),
        ]:
            with self.subTest(field=field):
                self.navigation()[collection][0][field] = value
                self.assertIn(field, self.check(1)["error"])

    def test_missing_or_invalid_fields(self):
        for keys, bad in [
            (("schema",), True), (("schema",), 2), (("brief",), " "), (("paths",), []),
            (("paths", 0, "kind"), "smoke"), (("paths", 1, "kind"), "golden"),
            (("paths", 1, "id"), "VISIT"), (("paths", 1, "id"), "bad/id"),
            (("paths", 0, "start"), None), (("paths", 0, "end"), []),
            (("paths", 0, "checkpoints"), []), (("paths", 0, "reset", "visible"), " "),
            (("paths", 0, "checkpoints", 0, "input"), 3),
            (("paths", 0, "checkpoints", 1, "id"), "open"),
            (("paths", 0, "checkpoints", 0, "visible"), ""),
            (("paths", 0, "command"), "unsupported"),
        ]:
            with self.subTest(keys=keys, value=bad):
                self.data = copy.deepcopy(EXAMPLE)
                target = self.data
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = bad
                self.assertIn(keys[-1], self.check(1)["error"])
        self.data = copy.deepcopy(EXAMPLE)
        del self.data["paths"][0]["reset"]
        self.assertIn("reset", self.check(1)["error"])

    def test_bad_input(self):
        for raw in ("{", '{"schema":1,"schema":2}', '{"schema":NaN}'):
            self.check(2, raw=raw)
        for name in ("QA", "missing.json", "../outside.json", str(self.plan), "//server/file", "NUL"):
            self.check(2, name)

    def test_link_guard_without_symlink_privilege(self):
        for mode, flags in [(stat.S_IFLNK, 0), (stat.S_IFDIR, 0x400)]:
            entry = SimpleNamespace(st_mode=mode, st_file_attributes=flags)
            with patch.object(Path, "lstat", return_value=entry):
                self.assertIn("links", self.check(2)["error"])


if __name__ == "__main__":
    unittest.main()
