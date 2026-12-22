import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Adversarial tests of committed-bundle visibility and recovery."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import winhide
from recoverable_run import run, verify_bundle, committed_bundle_path
from test_archaeologist_adversarial import git


class AtomicBundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repository"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Fixture")
        git(self.repo, "config", "user.email", "fixture@example.invalid")
        (self.repo / "base.txt").write_text("baseline")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "initial")
        git(self.repo, "branch", "identical")
        self.bundle = Path(self.tmp.name) / "committed-bundle"

    def test_complete_bundle(self):
        receipt = run(self.repo, self.bundle)
        self.assertTrue(receipt["pre_execution_context_matched"])
        self.assertFalse(receipt["native_execution_verified"])
        self.assertFalse(receipt["authority_attested"])
        self.assertEqual(set(p.name for p in committed_bundle_path(self.bundle).iterdir()),
                         {"report.json", "receipt.json", "commit.json"})
        self.assertEqual(verify_bundle(self.repo, self.bundle), receipt)

    def test_existing_bundle_never_overwritten(self):
        run(self.repo, self.bundle)
        original = (committed_bundle_path(self.bundle) / "commit.json").read_bytes()
        with self.assertRaises(FileExistsError):
            run(self.repo, self.bundle)
        self.assertEqual(original, (committed_bundle_path(self.bundle) / "commit.json").read_bytes())

    def test_interruption_preserves_uncommitted_stage(self):
        for point in ("after_report", "after_receipt", "before_commit"):
            with self.subTest(point=point):
                with self.assertRaisesRegex(RuntimeError, "Injected interruption"):
                    run(self.repo, self.bundle, interruption=point)
                self.assertFalse(self.bundle.exists())
                stages = list(self.bundle.parent.glob(".archaeology-bundle-*"))
                self.assertTrue(stages)
        receipt = run(self.repo, self.bundle)
        self.assertEqual(verify_bundle(self.repo, self.bundle), receipt)

    def test_competing_publishers_one_commit_marker(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        barrier = Barrier(2)
        def publish(_):
            barrier.wait()
            try:
                return run(self.repo, self.bundle)
            except FileExistsError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(publish, range(2)))
        self.assertEqual(len([r for r in results if r is not None]), 1)
        self.assertTrue(self.bundle.with_name(self.bundle.name + ".commit").is_file())
        self.assertEqual(verify_bundle(self.repo, self.bundle), next(r for r in results if r is not None))

    def test_marker_tampering_rejected(self):
        run(self.repo, self.bundle)
        marker = self.bundle.with_name(self.bundle.name + ".commit")
        # A hard-linked marker and staged commit.json share inode. Mutating it
        # should still be detected by required schema and member hashes.
        marker.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            verify_bundle(self.repo, self.bundle)

    def test_uncommitted_stage_never_qualified(self):
        with self.assertRaises(RuntimeError):
            run(self.repo, self.bundle, interruption="after_receipt")
        with self.assertRaisesRegex(ValueError, "No committed evidence marker"):
            verify_bundle(self.repo, self.bundle)

    def test_after_commit_interruption_can_be_verified(self):
        with self.assertRaisesRegex(RuntimeError, "after commit visibility"):
            run(self.repo, self.bundle, interruption="after_commit")
        # Recovery after the caller failed does not rerun or overwrite.
        saved = verify_bundle(self.repo, self.bundle)
        self.assertTrue(saved["pre_execution_context_matched"])
        with self.assertRaises(FileExistsError):
            run(self.repo, self.bundle)

    def test_independent_cli_recovery(self):
        import subprocess
        run(self.repo, self.bundle)
        command = [sys.executable,
                   str(Path(__file__).resolve().parents[1] / "tools" / "recoverable_run.py"),
                   "--repo", str(self.repo), "--bundle", str(self.bundle), "--verify"]
        result = winhide.run(command, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), verify_bundle(self.repo, self.bundle))

    def test_modified_report_rejected(self):
        run(self.repo, self.bundle)
        with (committed_bundle_path(self.bundle) / "report.json").open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_bundle(self.repo, self.bundle)

    def test_modified_receipt_rejected(self):
        run(self.repo, self.bundle)
        receipt_path = committed_bundle_path(self.bundle) / "receipt.json"
        original = json.loads(receipt_path.read_bytes())
        original["authority_attested"] = True
        receipt_path.write_text(json.dumps(original))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_bundle(self.repo, self.bundle)

    def test_tampered_bundle_cli_reports_clean_digest_mismatch(self):
        import subprocess
        run(self.repo, self.bundle)
        with (committed_bundle_path(self.bundle) / "report.json").open("ab") as stream:
            stream.write(b"x")
        command = [sys.executable,
                   str(Path(__file__).resolve().parents[1] / "tools" / "recoverable_run.py"),
                   "--repo", str(self.repo), "--bundle", str(self.bundle), "--verify"]
        result = winhide.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Bundle member digest mismatch", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_repo_changed_after_commit_rejected(self):
        run(self.repo, self.bundle)
        git(self.repo, "branch", "later")
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            verify_bundle(self.repo, self.bundle)

    def test_output_within_repo_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            run(self.repo, self.repo / "bundle")
        self.assertFalse((self.repo / "bundle").exists())

    def test_context_change_prevents_visibility(self):
        from execution_receipt import capture_execution_context
        original = capture_execution_context
        counter = [0]
        def changed(repo):
            counter[0] += 1
            v = original(repo)
            if counter[0] >= 3:
                v["refs"] = dict(v["refs"])
                v["refs"]["unexpected"] = "invalid"
            return v
        with patch("recoverable_run.capture_execution_context", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "Execution context changed"):
                run(self.repo, self.bundle)
        self.assertFalse(self.bundle.exists())


if __name__ == "__main__":
    unittest.main()
