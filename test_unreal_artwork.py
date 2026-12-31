"""Exercise the public command in an isolated installed UE 5.9 project."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def mesh(name, count, nanite=True):
    return dict(path="/Game/Table/" + name, kind="StaticMesh", revision="v1",
                nanite=nanite, triangles=12 if nanite else count,
                naniteTriangles=count if nanite else 0, size=[15, 10, 3])


def texture(name, w, h, cap=0):
    return dict(path="/Game/Table/" + name, kind="Texture2D", revision="v1",
                width=w, height=h, cap=cap)


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "App.uproject").write_text('{"FileVersion":3,"EngineAssociation":"5.9"}')
        self.kit = self.root / "Agent Kit"
        setup = self.call(Path(__file__).parent / "Shared/kit.py", "setup", self.root, "--apply")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        self.cli = self.kit / "Shared/kit.py"
        self.data = dict(schema=1, project="App.uproject", scope=["/Game"], assets=[])

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", *args], cwd=self.root,
                              capture_output=True, text=True, timeout=45)

    def audit(self, assets, *args, code=0):
        self.data["assets"] = assets
        (self.root / "input.json").write_text(json.dumps(self.data))
        run = self.call(self.cli, "artwork", "audit", "--inventory", "input.json", "--json", *args)
        self.assertEqual(run.returncode, code, run.stderr)
        return json.loads(run.stdout)

    def test_inclusive_texture_and_exclusive_mesh_limits(self):
        assets = [texture("Small", 4095, 1024), texture("Tall", 2048, 4096),
                  texture("Wide", 4096, 512), texture("Capped", 8192, 4096, 2048),
                  mesh("Exact", 1000000), mesh("Over", 1000001), mesh("Legacy", 1000001, False)]
        report = self.audit(assets)
        self.assertEqual(report, self.audit(assets[::-1]))
        rows = {r["path"].split("/")[-1]: r for r in report["findings"]}
        self.assertEqual(set(rows), {"Tall", "Wide", "Capped", "Over", "Legacy"})
        self.assertIn("nanite-off", rows["Legacy"]["reasons"])
        self.assertIn("over-million", rows["Legacy"]["reasons"])
        self.assertEqual(rows["Over"]["count"], 1000001)
        self.assertEqual(rows["Capped"]["cap"], 2048)
        self.assertEqual(report["pending"], 5)
        self.assertIn("artwork audit", self.call(self.cli, "rules").stdout)

    def test_relative_density_and_role(self):
        fork, plate = mesh("Fork", 750000), mesh("Plate", 20000)
        rows = self.audit([fork, plate])["findings"]
        self.assertEqual([r["path"] for r in rows], [fork["path"]])
        self.assertIn("relative-density", rows[0]["reasons"])
        (self.root / "use.json").write_text(json.dumps({fork["path"]: "hero"}))
        self.assertEqual(self.audit([fork, plate], "--context", "use.json")["pending"], 0)

    def test_reuse_only_for_accepted_unchanged_art(self):
        item = texture("A", 4096, 4096)
        row = self.audit([item])["findings"][0]
        adr = self.kit / "Documentation/ADRs/Project/ADR-1234-art.md"
        adr.parent.mkdir(parents=True, exist_ok=True)
        for status, pending in [("proposed", 1), ("accepted", 0), ("superseded", 1), ("accepted", 0)]:
            adr.write_text(f"---\ntype: decision\nstatus: {status}\n---\n# ADR-1234. Art\n\n"
                           f"Artwork-keep: {row['key']}\n")
            report = self.audit([item])
            self.assertEqual(report["pending"], pending)
            self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(self.audit([dict(item, revision="v2")])["pending"], 1)
        (self.root / "use.json").write_text(json.dumps({item["path"]: "floor"}))
        self.assertEqual(self.audit([item], "--context", "use.json")["pending"], 1)

    def test_incomplete_is_never_clean(self):
        for assets in ([], [mesh("Missing", None)], [texture("Missing", 0, 1)]):
            self.assertTrue(self.audit(assets, code=1)["gaps"])

    def test_nearby_sizes_and_distant_scales(self):
        fork = mesh("Fork", 750000)
        plate = dict(mesh("Plate", 20000), size=[26, 26, 1])
        wall = dict(mesh("Wall", 800000), size=[800, 300, 10])
        report = self.audit([fork, plate, wall])
        self.assertEqual([r["path"] for r in report["findings"]], [fork["path"]])
        self.assertEqual(report["findings"][0]["peerMedian"], 20000)

    def test_a_missing_nanite_count_cannot_hide_a_large_lod(self):
        item = dict(mesh("Incomplete", 0), triangles=1200000)
        report = self.audit([item], code=1)
        self.assertTrue(report["gaps"])
        self.assertEqual(report["findings"][0]["basis"], "triangles")
        self.assertIn("over-million", report["findings"][0]["reasons"])

    def test_markdown_report_and_no_source_edits(self):
        self.data["assets"] = [texture("Wide", 4096, 512, 1024), mesh("Plain", 2000000, False)]
        path = self.root / "input.json"
        path.write_text(json.dumps(self.data))
        before = path.read_bytes()
        run = self.call(self.cli, "artwork", "audit", "--inventory", "input.json")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(before, path.read_bytes())
        report, = (self.root / "Saved/Artwork").glob("*/Review.md")
        text = report.read_text(encoding="utf8")
        self.assertIn("4096 x 512 source, cap 1024", text)
        self.assertIn("2,000,000", text)
        self.assertIn("2 pending", text)

    def test_wrong_project_and_duplicate_rejected(self):
        item = mesh("A", 100)
        for project, assets in [("Other.uproject", [item]), ("App.uproject", [item, item])]:
            self.data.update(project=project, assets=assets)
            (self.root / "bad.json").write_text(json.dumps(self.data))
            run = self.call(self.cli, "artwork", "audit", "--inventory", "bad.json")
            self.assertEqual(run.returncode, 2)
            self.assertIn("inventory", run.stderr.lower())
