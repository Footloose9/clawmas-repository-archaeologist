"""Verify the synthetic benchmark's independently known file-change counts."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from generate_operational_shape_fixture import create, SCENARIOS
from archaeologist_v2 import analyze
from test_archaeologist_adversarial import git


class OperationalShapeTests(unittest.TestCase):
    def test_432_file_experiments_preserve_distinct_variants(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-operational-") as temp:
            root = Path(temp) / "synthetic"
            evidence = create(root)
            self.assertEqual(evidence["baseline_files"], 432)
            self.assertEqual(len(git(root, "ls-tree", "-r", "--name-only", "main").splitlines()), 432)
            report = analyze(root)
            self.assertEqual(report["branch_count_excluding_baseline"], 3)
            self.assertEqual(report["repository_layout"]["kind"], "standalone")
            actual = {entry["branch"]: entry for entry in report["branches"]}
            self.assertEqual(set(actual), set(SCENARIOS))
            for name, expected in SCENARIOS.items():
                entry = actual[name]
                self.assertEqual(len(entry["observed_file_changes"]), len(expected))
                self.assertEqual({x["path"] for x in entry["observed_file_changes"]}, set(expected))
                self.assertEqual(entry["lineage"]["classification"], "baseline_ancestor_of_tip")
                self.assertEqual(entry["lineage"]["tip_commit_not_reachable_count"], 1)
                self.assertEqual(entry["recovery_review_gate"], "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
                self.assertFalse(entry["auto_delete_authorized"])
                self.assertFalse(entry["auto_merge_authorized"])
            self.assertEqual(git(root, "status", "--porcelain"), "")

    def test_existing_fixture_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            source.mkdir()
            sentinel = source / "preserve.txt"
            sentinel.write_text("valuable original")
            with self.assertRaisesRegex(ValueError, "refusing overwrite"):
                create(source)
            self.assertEqual(sentinel.read_text(), "valuable original")


if __name__ == "__main__":
    unittest.main()
