"""Independent known-outcome acceptance for ten contrasting synthetic histories."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from generate_judge_ground_truth import create, EXPECTED_LINEAGE
from archaeologist_v2 import analyze
from generate_fixture import run


class JudgeGroundTruthTests(unittest.TestCase):
    def test_all_ten_distinct_histories_are_classified_without_mutation(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-judge-") as temp:
            repo = Path(temp) / "new-repo"
            fixture = create(repo)
            report = analyze(repo)
            observed = {entry["branch"]: entry for entry in report["branches"]}
            self.assertEqual(len(observed), 10)
            self.assertEqual(set(observed), set(EXPECTED_LINEAGE))
            self.assertEqual(report["branch_count_excluding_baseline"], 10)
            self.assertEqual(len(run(repo, "ls-tree", "-r", "--name-only", "main").splitlines()), fixture["baseline_files"])
            for name, lineage in EXPECTED_LINEAGE.items():
                branch = observed[name]
                self.assertEqual(branch["lineage"]["classification"], lineage, name)
                self.assertFalse(branch["auto_merge_authorized"], name)
                self.assertFalse(branch["auto_delete_authorized"], name)
            for name in ("same-head", "ancestor-snapshot"):
                self.assertEqual(observed[name]["recovery_review_gate"], "NO_RECOVERY_REQUIRED_BY_ANCESTRY")
            self.assertEqual(observed["history-reverted"]["recovery_review_gate"], "REVIEW_HISTORY_ONLY")
            self.assertEqual(observed["history-reverted"]["lineage"]["tip_commit_not_reachable_count"], 2)
            self.assertEqual(observed["history-reverted"]["observed_file_changes"], [])
            self.assertEqual(observed["diverged-feature"]["recovery_review_gate"], "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
            self.assertEqual(observed["same-path-conflict"]["observed_file_changes"][0]["status"], "modified_same_path")
            self.assertEqual(observed["exact-duplicate"]["observed_file_changes"][0]["status"], "content_already_in_baseline")
            relocated = observed["exact-relocation"]["exact_content_relocation_candidates"]
            self.assertEqual(len(relocated), 1)
            self.assertEqual((relocated[0]["from_path"], relocated[0]["to_path"]), ("docs/record.txt", "archive/record.txt"))
            self.assertFalse(relocated[0]["rename_intent_proven"])
            cross = report["cross_branch_content_equivalence"]
            self.assertTrue(any({"parallel-alt-a", "parallel-alt-b"} <=
                                {x["branch"] for x in row["occurrences"]} for row in cross))
            self.assertEqual(run(repo, "status", "--porcelain"), "")

    def test_existing_destination_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "existing"
            path.mkdir()
            marker = path / "preserve.txt"
            marker.write_text("valuable input", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "refusing overwrite"):
                create(path)
            self.assertEqual(marker.read_text(encoding="utf-8"), "valuable input")


if __name__ == "__main__":
    unittest.main()
