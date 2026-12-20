"""Adversarial tests: verification must re-derive the report, not trust the chain."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from recoverable_run import run, verify_bundle, committed_bundle_path
from execution_receipt import verify_persisted_receipt
from test_archaeologist_adversarial import git


def _encode_json(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


class RederivationTests(unittest.TestCase):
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
        git(self.repo, "checkout", "-b", "feature")
        (self.repo / "feature.txt").write_text("feature")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "feature")
        git(self.repo, "checkout", "main")
        (self.repo / "main.txt").write_text("main")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "main")
        self.bundle = Path(self.tmp.name) / "committed-bundle"

    def _forge(self):
        stage = committed_bundle_path(self.bundle)
        report = json.loads((stage / "report.json").read_bytes())
        target = next(b for b in report["branches"]
                      if b.get("recovery_review_gate") == "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
        target["recovery_review_gate"] = "NO_RECOVERY_REQUIRED_BY_ANCESTRY"
        report_bytes = _encode_json(report)
        receipt = json.loads((stage / "receipt.json").read_bytes())
        receipt["sha256"] = hashlib.sha256(report_bytes).hexdigest()
        receipt_bytes = _encode_json(receipt)
        marker = json.loads((stage / "commit.json").read_bytes())
        marker["report_sha256"] = receipt["sha256"]
        marker["files"] = {"report.json": hashlib.sha256(report_bytes).hexdigest(),
                           "receipt.json": hashlib.sha256(receipt_bytes).hexdigest()}
        marker_bytes = _encode_json(marker)
        (stage / "report.json").write_bytes(report_bytes)
        (stage / "receipt.json").write_bytes(receipt_bytes)
        (stage / "commit.json").write_bytes(marker_bytes)
        self.bundle.with_name(self.bundle.name + ".commit").write_bytes(marker_bytes)
        return report_bytes, receipt

    def test_forged_self_consistent_bundle_rejected(self):
        receipt = run(self.repo, self.bundle)
        self.assertEqual(verify_bundle(self.repo, self.bundle), receipt)
        report_bytes, forged_receipt = self._forge()
        # The forged chain is internally consistent: digest-only verification
        # accepts it. That is exactly why verification must re-derive.
        verify_persisted_receipt(self.repo, report_bytes, forged_receipt)
        with self.assertRaisesRegex(ValueError, "live re-derivation"):
            verify_bundle(self.repo, self.bundle)

    def test_repository_change_after_commit_rejected(self):
        run(self.repo, self.bundle)
        (self.repo / "late.txt").write_text("late")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "late")
        with self.assertRaises(ValueError):
            verify_bundle(self.repo, self.bundle)


if __name__ == "__main__":
    unittest.main()
