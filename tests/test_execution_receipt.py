import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from execution_receipt import recovery_decision, checkpoint_identity


class RecoveryTests(unittest.TestCase):
    def test_timeout_preserves_checkpoint(self):
        self.assertEqual(recovery_decision(provider_status="idle_timeout",
            checkpoint_verified=True, autonomous_tool_verified=False,
            attempts=1, retry_budget=2), "RESUME_VERIFIED_CHECKPOINT")

    def test_exhausted_retry_degrades(self):
        self.assertEqual(recovery_decision(provider_status="idle_timeout",
            checkpoint_verified=True, autonomous_tool_verified=False,
            attempts=2, retry_budget=2), "DEGRADED_DETERMINISTIC_EVIDENCE")

    def test_provider_success_alone_not_autonomous_success(self):
        self.assertEqual(recovery_decision(provider_status="success",
            checkpoint_verified=True, autonomous_tool_verified=False,
            attempts=1, retry_budget=2), "DEGRADED_DETERMINISTIC_EVIDENCE")

    def test_no_evidence_fails(self):
        self.assertEqual(recovery_decision(provider_status="error",
            checkpoint_verified=False, autonomous_tool_verified=False,
            attempts=1, retry_budget=2), "FAILED_UNQUALIFIED")

    def test_boolean_retry_budget_rejected(self):
        for attempts, budget in ((True, 2), (1, False)):
            with self.assertRaises(ValueError):
                recovery_decision(provider_status="idle_timeout",
                    checkpoint_verified=True, autonomous_tool_verified=False,
                    attempts=attempts, retry_budget=budget)

    def test_checkpoint_wrong_schema(self):
        with self.assertRaises(ValueError):
            checkpoint_identity(b"{}", "main", "abc",
                                expected_refs={}, expected_digest="")

    def test_live_checkpoint_invalidation(self):
        import tempfile
        import json
        import hashlib
        from archaeologist_v2 import analyze
        from execution_receipt import capture_refs, verify_live_checkpoint
        from test_archaeologist_adversarial import git
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            git(repo, "init", "-b", "main")
            git(repo, "config", "user.name", "Fixture")
            git(repo, "config", "user.email", "fixture@example.invalid")
            (repo / "base.txt").write_text("fixture")
            git(repo, "add", ".")
            git(repo, "commit", "-m", "base")
            refs = capture_refs(repo)
            payload = json.dumps(analyze(repo)).encode()
            receipt = {"baseline": "main", "refs": refs,
                       "sha256": hashlib.sha256(payload).hexdigest()}
            self.assertEqual(verify_live_checkpoint(repo, payload, receipt),
                             receipt["sha256"])
            git(repo, "branch", "new-branch")
            with self.assertRaisesRegex(ValueError, "Live repository reference mismatch"):
                verify_live_checkpoint(repo, payload, receipt)

    def test_checkpoint_binding(self):
        import json
        import hashlib
        report = {"schema": "clawmas.archaeologist.census.v2",
                  "baseline_branch": "main", "baseline_head": "abc",
                  "branch_count_excluding_baseline": 1,
                  "branches": [{"branch": "feature", "head": "def",
                                "auto_merge_authorized": False,
                                "auto_delete_authorized": False}]}
        payload = json.dumps(report).encode()
        digest = hashlib.sha256(payload).hexdigest()
        refs = {"main": "abc", "feature": "def"}
        self.assertEqual(checkpoint_identity(payload, "main", "abc",
                         expected_refs=refs, expected_digest=digest), digest)
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            checkpoint_identity(payload, "main", "abc",
                expected_refs={"main": "abc", "feature": "changed"},
                expected_digest=digest)
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            checkpoint_identity(payload + b" ", "main", "abc",
                expected_refs=refs, expected_digest=digest)
