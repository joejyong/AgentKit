"""Exercise the installed launcher and simulate foreground checks without using a desktop."""
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

import test_unreal_publish as fixture


class ReplayDisplay(unittest.TestCase):
    def setUp(self):
        project = fixture.PublishTests()
        project.setUp()
        self.addCleanup(project.doCleanups)
        self.demo = project
        self.demo.promote("first", "--apply")

    def plan(self, *args):
        return json.loads(self.demo.call("launch", *args))

    def test_existing_replay_and_explicit_unattended_runs(self):
        for flags in (("--arg=-VisitRun=C:/my cases/route.json", "--arg=-VisitExit"),
                      ("--arg=-visitrun=route.json",), ("--arg=-Unattended",),
                      ("--arg=-ExecCmds=Automation RunTests Demo",), ("--test",),
                      ("--desktop", "present"), ("--desktop", "away")):
            with self.subTest(args=flags):
                item, = self.plan(*flags)
                self.assertEqual(item["args"].count("-RenderOffscreen"), 1)
                self.assertTrue(all(arg.split("=", 1)[1] in item["args"] for arg in flags if arg.startswith("--arg=")))
        self.assertFalse((self.demo.pub / "Runs").exists())

    def test_explicit_offscreen_and_normal_open(self):
        manual, = self.plan()
        self.assertNotIn("-RenderOffscreen", manual["args"])
        test, = self.plan("--arg=-renderoffscreen", "--arg=-VisitRun=route.json")
        self.assertEqual([s.lower() for s in test["args"]].count("-renderoffscreen"), 1)
        self.assertEqual(test["desktop"], "present")

    def test_pair_with_one_script_protects_both_windows(self):
        self.demo.promote("second", "--apply")
        self.demo.call("compare", "first", "--apply")
        for flag in ("--arg=-VisitRun=live.json", "--compare-arg=-VisitRun=base.json"):
            plans = self.plan("--both", flag)
            self.assertEqual(len(plans), 2)
            self.assertTrue(all("-RenderOffscreen" in p["args"] for p in plans))

    def test_away_is_scoped_and_never_forces_visibility(self):
        away, = self.plan("--desktop", "away", "--test")
        self.assertIn("-RenderOffscreen", away["args"])
        foreground, = self.plan("--desktop", "away", "--foreground", "--timeout", "60")
        self.assertNotIn("-RenderOffscreen", foreground["args"])
        self.assertEqual(foreground["desktop"], "away")
        self.assertIn("-RenderOffscreen", self.plan("--test")[0]["args"])
        for args in (("--foreground",), ("--desktop", "present", "--foreground"),
                     ("--desktop", "away", "--foreground", "--arg=-RenderOffscreen"),
                     ("--desktop", "away", "--foreground", "--timeout", "0")):
            with self.subTest(args=args):
                self.demo.call("launch", *args, code=2)
        self.assertFalse((self.demo.pub / "Runs").exists())

    def run_mock(self, flags, readings, *, completion=None):
        module = self.demo.root / "Agent Kit/Shared/Modules/Unreal"
        sys.path.insert(0, str(module))
        self.addCleanup(sys.path.remove, str(module))
        import publish
        proc = mock.MagicMock(pid=271)
        proc.poll.return_value = None
        if completion:
            proc.poll.side_effect = completion
        self.proc = proc
        with mock.patch.object(publish.guard, "snapshot", return_value={}), \
                mock.patch.object(publish, "check", return_value={}), \
                mock.patch.object(publish, "last_input", side_effect=readings, create=True) as sample, \
                mock.patch.object(publish.time, "sleep"), \
                mock.patch.object(publish.subprocess, "Popen", return_value=proc) as spawn, \
                mock.patch("builtins.print"):
            self.spawn = spawn
            self.sample = sample
            publish.run(self.demo.root, self.demo.project, ["launch", *flags, "--apply"])

    def test_apply_uses_offscreen_without_touching_windows_input(self):
        self.run_mock(["--arg=-VisitRun=path.json"], [])
        self.assertIn("-RenderOffscreen", self.spawn.call_args.args[0])
        self.sample.assert_not_called()
        self.proc.terminate.assert_not_called()

    def test_human_input_during_startup_yields_the_owned_process(self):
        with self.assertRaisesRegex(ValueError, "input"):
            self.run_mock(["--desktop", "away", "--foreground"], [40, 40, 1])
        self.proc.terminate.assert_called_once_with()
        self.spawn.assert_called_once()

    def test_no_foreground_without_a_working_input_guard(self):
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.run_mock(["--desktop", "away", "--foreground"], ValueError("input guard unavailable"))
        self.spawn.assert_not_called()

    def test_human_return_after_preflight_still_stops_test(self):
        samples = iter([10, 10, 10, 11])
        def after_startup():
            return next(samples) if self.proc.poll.call_count >= 2 else 10
        with self.assertRaisesRegex(ValueError, "input"):
            self.run_mock(["--desktop", "away", "--foreground", "--wait", "1"], after_startup)
        self.proc.terminate.assert_called_once_with()

    def test_limit_stops_an_unfinished_foreground_test(self):
        with self.assertRaisesRegex(ValueError, "timeout"):
            self.run_mock(["--desktop", "away", "--foreground", "--wait", "1", "--timeout", "2"], lambda: 10)
        self.proc.terminate.assert_called_once_with()

    def test_normal_completion_of_a_foreground_test(self):
        self.run_mock(["--desktop", "away", "--foreground"], lambda: 40, completion=[None, None, 0])
        self.proc.terminate.assert_not_called()
        self.sample.assert_called()
