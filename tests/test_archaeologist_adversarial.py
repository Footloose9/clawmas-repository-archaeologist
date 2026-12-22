import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Adversarial history cases. Synthetic repositories only; no recovery decisions executed."""
import subprocess
import winhide
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from archaeologist_v2 import analyze


def git(repo, *args):
    """Run Git for fixture setup with the native binary and bounded retries.

    Whole-suite runs on Windows occasionally fail a clone with exit 128 under
    transient host load; retrying the fixture command keeps that from looking
    like a product defect while still surfacing the final failure verbatim.
    """
    from archaeologist import git_executable
    last = None
    for attempt in range(4):
        try:
            return winhide.run([git_executable(), "-C", str(repo), *args],
                               check=True, capture_output=True, text=True).stdout.strip()
        except subprocess.CalledProcessError as exc:
            last = exc
            time.sleep(0.5 * (attempt + 1))
    raise last


class AdversarialAncestryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="clawmas-adversarial-")
        self.repo = Path(self.temp.name) / "case"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Clawmas Fixture")
        git(self.repo, "config", "user.email", "fixture@example.invalid")
        (self.repo / "base.txt").write_text("original\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "initial")
        self.root = git(self.repo, "rev-parse", "HEAD")

    def tearDown(self):
        self.temp.cleanup()

    def test_true_divergence_keeps_unmerged_history_visible(self):
        git(self.repo, "switch", "-c", "recoverable")
        (self.repo / "feature.txt").write_text("potentially valuable\n", encoding="utf-8")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "branch work")
        feature_head = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "switch", "main")
        (self.repo / "base.txt").write_text("updated on main\n", encoding="utf-8")
        git(self.repo, "commit", "-am", "baseline continues")
        baseline_head = git(self.repo, "rev-parse", "HEAD")
        before = git(self.repo, "status", "--porcelain")
        result = analyze(self.repo)
        after = git(self.repo, "status", "--porcelain")
        case = next(b for b in result["branches"] if b["branch"] == "recoverable")
        self.assertEqual(case["lineage"]["classification"], "diverged_from_baseline")
        self.assertEqual(case["merge_base"], self.root)
        self.assertEqual(case["lineage"]["tip_commits_not_reachable_from_baseline"], [feature_head])
        self.assertEqual(case["recovery_review_gate"], "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
        self.assertFalse(case["auto_merge_authorized"])
        self.assertFalse(case["auto_delete_authorized"])
        self.assertEqual(git(self.repo, "rev-parse", "main"), baseline_head)
        self.assertEqual(git(self.repo, "rev-parse", "recoverable"), feature_head)
        self.assertEqual(before, after)

    def test_same_tree_with_unmerged_history_requires_history_review(self):
        git(self.repo, "switch", "-c", "change-then-revert")
        (self.repo / "base.txt").write_text("temporary\n", encoding="utf-8")
        git(self.repo, "commit", "-am", "temporary change")
        (self.repo / "base.txt").write_text("original\n", encoding="utf-8")
        git(self.repo, "commit", "-am", "revert to baseline content")
        git(self.repo, "switch", "main")
        result = analyze(self.repo)
        case = next(b for b in result["branches"] if b["branch"] == "change-then-revert")
        self.assertEqual(case["classification"], "same_tree_as_baseline")
        self.assertEqual(case["lineage"]["classification"], "baseline_ancestor_of_tip")
        self.assertEqual(case["lineage"]["tip_commit_not_reachable_count"], 2)
        self.assertEqual(case["recovery_review_gate"], "REVIEW_HISTORY_ONLY")
        self.assertFalse(case["auto_delete_authorized"])


if __name__ == "__main__":
    unittest.main()
