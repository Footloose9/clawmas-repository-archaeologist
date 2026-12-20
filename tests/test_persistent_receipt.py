"""Native repository identity and durable execution receipt adversarial cases."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from archaeologist_v2 import analyze
from execution_receipt import (create_receipt, publish_receipt, verify_persisted_receipt)
from test_archaeologist_adversarial import git


class PersistentReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "source"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Fixture")
        git(self.repo, "config", "user.email", "fixture@example.invalid")
        (self.repo / "base.txt").write_text("data")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "initial")
        self.payload = json.dumps(analyze(self.repo), sort_keys=True).encode()
        self.receipt = create_receipt(self.repo, self.payload)

    def test_receipt_roundtrip_and_no_overwrite(self):
        dest = Path(self.temp.name) / "receipt.json"
        publish_receipt(self.repo, dest, self.receipt)
        saved = json.loads(dest.read_text())
        self.assertEqual(verify_persisted_receipt(self.repo, self.payload, saved),
                         hashlib.sha256(self.payload).hexdigest())
        self.assertFalse(saved["native_execution_verified"])
        self.assertFalse(saved["authority_attested"])
        with self.assertRaises(FileExistsError):
            publish_receipt(self.repo, dest, self.receipt)

    def test_linked_worktree_receipt_bound_to_worktree(self):
        from execution_receipt import repository_identity
        linked = Path(self.temp.name) / "linked"
        git(self.repo, "worktree", "add", "-b", "linked", str(linked))
        payload = json.dumps(analyze(linked), sort_keys=True).encode()
        receipt = create_receipt(linked, payload)
        self.assertEqual(verify_persisted_receipt(linked, payload, receipt),
                         hashlib.sha256(payload).hexdigest())
        with self.assertRaisesRegex(ValueError, "Repository identity"):
            verify_persisted_receipt(self.repo, payload, receipt)
        self.assertEqual(repository_identity(linked)["repository_layout"]["kind"],
                         "linked_worktree")

    def test_different_repo_same_commit_rejected(self):
        other = Path(self.temp.name) / "other"
        git(self.repo, "clone", "--no-local", str(self.repo), str(other))
        with self.assertRaisesRegex(ValueError, "Repository identity"):
            verify_persisted_receipt(other, self.payload, self.receipt)

    def test_branch_changed_rejected(self):
        git(self.repo, "branch", "new")
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            verify_persisted_receipt(self.repo, self.payload, self.receipt)

    def test_shallow_boundary_changed_rejected(self):
        root = git(self.repo, "rev-parse", "HEAD")
        (self.repo / ".git" / "shallow").write_bytes((root + "\n").encode())
        with self.assertRaisesRegex(ValueError, "ancestry boundary"):
            verify_persisted_receipt(self.repo, self.payload, self.receipt)

    def test_engine_source_modified_rejected(self):
        forged = dict(self.receipt)
        forged["engine"] = dict(self.receipt["engine"])
        forged["engine"]["archaeologist.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "engine changed"):
            verify_persisted_receipt(self.repo, self.payload, forged)

    def test_report_changed_rejected(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            verify_persisted_receipt(self.repo, self.payload + b" ", self.receipt)


if __name__ == "__main__":
    unittest.main()
