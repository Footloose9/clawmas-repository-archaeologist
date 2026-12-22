import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Targeted tests for tools/run_workflow.py hardening (R222).

Covers the adversarial review findings: subprocess launch errors, interrupted
state, output digest binding, output/source separation, and no-clobber
behavior. Happy-path compatibility is exercised against the real tool chain.
"""
import hashlib
import json
import subprocess
import winhide
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import run_workflow
from generate_fixture import create as create_fixture

TOOLS = Path(run_workflow.__file__).resolve().parent


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RunWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.repo = Path(cls._tmp.name) / "fixture_repo"
        create_fixture(cls.repo)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _out(self, name):
        return Path(self._tmp.name) / name

    def _argv(self, out, repo=None, timeout=None):
        argv = ["run_workflow.py", "--repo", str(repo or self.repo), "--output", str(out)]
        if timeout is not None:
            argv.extend(["--timeout", str(timeout)])
        return argv

    def _main(self, out, repo=None, timeout=None):
        with mock.patch.object(sys, "argv", self._argv(out, repo, timeout)):
            return run_workflow.main()

    # -- real end-to-end ---------------------------------------------------

    def test_full_workflow_success_and_digest_binding(self):
        out = self._out("wf_success")
        args = [sys.executable, str(TOOLS / "run_workflow.py"),
                "--repo", str(self.repo), "--output", str(out)]
        proc = winhide.run(args, capture_output=True, text=True, timeout=600)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        summary = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
        self.assertTrue(summary["success"], summary)
        self.assertFalse(summary["interrupted"])
        self.assertEqual([s["exit_code"] for s in summary["steps"]], [0, 0, 0])
        digests = summary["artifact_digests"]
        self.assertEqual(summary["report"], "evidence.commit")
        self.assertIn("evidence.commit", digests)
        self.assertEqual(digests["evidence.commit"], _sha(out / "evidence.commit"))
        self.assertEqual(digests["exhibit.html"], _sha(out / "exhibit.html"))
        for step in ("analysis", "verification", "exhibit"):
            self.assertIn(step + ".log", digests)
        # The marker digest-binds report.json and receipt.json in its manifest.
        marker = json.loads((out / "evidence.commit").read_text(encoding="utf-8"))
        stage = out / marker["stage"]
        self.assertEqual(marker["files"]["report.json"],
                         _sha(stage / "report.json"))
        self.assertEqual(marker["report_sha256"], marker["files"]["report.json"])
        self.assertEqual(_sha(out / "evidence.commit"),
                         _sha(stage / "commit.json"))

    # -- boundary guards ----------------------------------------------------

    def test_output_inside_source_rejected(self):
        for bad_out in (self.repo, self.repo / "nested", self.repo.parent):
            with self.subTest(out=str(bad_out)):
                with self.assertRaises(SystemExit):
                    self._main(bad_out)

    def test_missing_repo_clean_error(self):
        with self.assertRaises(SystemExit):
            self._main(self._out("wf_missing_repo"), repo=self._out("no_such_repo"))

    def test_existing_output_no_clobber(self):
        out = self._out("wf_existing")
        out.mkdir(parents=True)
        sentinel = out / "sentinel.txt"
        sentinel.write_text("prior evidence", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self._main(out)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "prior evidence")
        self.assertFalse((out / "workflow.json").exists())

    # -- failure recording --------------------------------------------------

    def test_failing_step_records_partial_evidence(self):
        out = self._out("wf_fail_step")
        fake = mock.Mock(returncode=1)
        with mock.patch.object(run_workflow.winhide, "run", return_value=fake):
            code = self._main(out)
        self.assertEqual(code, 1)
        summary = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["success"])
        self.assertEqual(summary["steps"], [{"step": "analysis", "exit_code": 1}])
        self.assertIn("analysis.log", summary["artifact_digests"])
        self.assertNotIn("exhibit.html", summary["artifact_digests"])

    def test_launch_error_recorded_not_lost(self):
        out = self._out("wf_launch_err")
        with mock.patch.object(run_workflow.winhide, "run",
                               side_effect=OSError("spawn failed")):
            code = self._main(out)
        self.assertEqual(code, 1)
        summary = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["success"])
        step = summary["steps"][0]
        self.assertEqual(step["step"], "analysis")
        self.assertIsNone(step["exit_code"])
        self.assertIn("spawn failed", step["launch_error"])

    def test_timeout_state_preserved(self):
        out = self._out("wf_timeout")
        timeout_error = subprocess.TimeoutExpired(["fake-step"], timeout=1)
        with mock.patch.object(run_workflow.winhide, "run", side_effect=timeout_error):
            code = self._main(out, timeout=1)
        self.assertEqual(code, 1)
        summary = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["success"])
        self.assertFalse(summary["interrupted"])
        self.assertEqual(summary["steps"], [{
            "step": "analysis", "exit_code": None,
            "timed_out": True, "timeout_seconds": 1,
        }])

    def test_interrupted_state_preserved(self):
        out = self._out("wf_interrupted")
        ok = mock.Mock(returncode=0)
        effects = [ok, KeyboardInterrupt()]

        def effect(*args, **kwargs):
            item = effects.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item

        with mock.patch.object(run_workflow.winhide, "run", side_effect=effect):
            code = self._main(out)
        self.assertEqual(code, 1)
        summary = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["success"])
        self.assertTrue(summary["interrupted"])
        self.assertEqual(summary["steps"][0], {"step": "analysis", "exit_code": 0})
        step = summary["steps"][1]
        self.assertEqual(step["step"], "verification")
        self.assertIsNone(step["exit_code"])
        self.assertTrue(step["interrupted"])


if __name__ == "__main__":
    unittest.main()
