import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from archaeologist import analyze
from generate_fixture import create


class ArchaeologistFixtureTest(unittest.TestCase):
    def test_synthetic_branch_census(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-test-") as folder:
            root = Path(folder) / "challenge"
            create(root)
            result = analyze(root)
            self.assertEqual(result["branch_count_excluding_baseline"], 4)
            by_name = {entry["branch"]: entry for entry in result["branches"]}
            self.assertEqual(set(by_name), {"feature-search", "feature-conflict", "feature-duplicate", "feature-alternate"})
            for branch in by_name.values():
                self.assertEqual(len(branch["branch_unique_commit_ids"]), 1)
                self.assertEqual(len(branch["observed_file_changes"]), 1)
            self.assertEqual(by_name["feature-search"]["observed_file_changes"][0]["status"], "new_content")
            self.assertEqual(by_name["feature-conflict"]["observed_file_changes"][0]["status"], "modified_same_path")
            duplicate = by_name["feature-duplicate"]["observed_file_changes"][0]
            self.assertEqual(duplicate["status"], "content_already_in_baseline")
            self.assertEqual(duplicate["baseline_same_content_paths"], ["common.txt"])
            self.assertEqual(by_name["feature-alternate"]["observed_file_changes"][0]["status"], "new_content")
            self.assertNotEqual(by_name["feature-search"]["observed_file_changes"][0]["sha256"],
                                by_name["feature-alternate"]["observed_file_changes"][0]["sha256"])
            self.assertFalse(result["constraints"]["mutates_repository"])


if __name__ == "__main__":
    unittest.main()
