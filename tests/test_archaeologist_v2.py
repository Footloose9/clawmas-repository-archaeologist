import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

import subprocess
import winhide
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from archaeologist_v2 import analyze
from generate_fixture import create


def git(repo, *args):
    return winhide.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True
    ).stdout.strip()


class AncestryAndRelocationTests(unittest.TestCase):
    def test_existing_four_branch_benchmark(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-r170-") as folder:
            root = Path(folder) / "benchmark"
            create(root)
            result = analyze(root)
            self.assertEqual(result["schema"], "clawmas.archaeologist.census.v2")
            self.assertEqual(result["branch_count_excluding_baseline"], 4)
            for branch in result["branches"]:
                self.assertEqual(branch["lineage"]["classification"], "baseline_ancestor_of_tip")
                self.assertEqual(branch["lineage"]["tip_commit_not_reachable_count"], 1)
                self.assertEqual(branch["recovery_review_gate"], "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
                self.assertFalse(branch["auto_merge_authorized"])
                self.assertFalse(branch["auto_delete_authorized"])

    def test_integrated_branch_and_exact_content_relocation(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-r170-lineage-") as folder:
            root = Path(folder) / "benchmark"
            root.mkdir()
            git(root, "init", "-b", "main")
            git(root, "config", "user.name", "Clawmas Test")
            git(root, "config", "user.email", "fixture@example.invalid")
            path = root / "engine.py"
            path.write_text("def score(x):\n    return x\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "baseline")
            git(root, "switch", "-c", "already-integrated")
            path.write_text("def score(x):\n    return x * 2\n")
            git(root, "commit", "-am", "integrated change")
            integrated_tip = git(root, "rev-parse", "HEAD")
            git(root, "switch", "main")
            git(root, "merge", "--ff-only", "already-integrated")
            path.write_text("def score(x):\n    return x * 3\n")
            git(root, "commit", "-am", "superseding main revision")
            git(root, "switch", "-c", "still-divergent", "main")
            path.write_text("def score(x):\n    return x * 4\n")
            git(root, "commit", "-am", "unmerged change")
            git(root, "switch", "-c", "renamed-module", "main")
            (root / "modules").mkdir()
            git(root, "mv", "engine.py", "modules/engine.py")
            git(root, "commit", "-m", "move implementation unchanged")
            git(root, "switch", "main")

            result = analyze(root)
            by_name = {b["branch"]: b for b in result["branches"]}
            self.assertEqual(by_name["already-integrated"]["classification"], "distinct_from_baseline")
            self.assertEqual(by_name["already-integrated"]["lineage"]["classification"], "tip_ancestor_of_baseline")
            self.assertEqual(by_name["already-integrated"]["lineage"]["tip_commit_not_reachable_count"], 0)
            self.assertEqual(by_name["already-integrated"]["recovery_review_gate"], "NO_RECOVERY_REQUIRED_BY_ANCESTRY")
            self.assertEqual(by_name["still-divergent"]["lineage"]["tip_commit_not_reachable_count"], 1)
            self.assertEqual(by_name["still-divergent"]["recovery_review_gate"], "MANUAL_REVIEW_OF_UNMERGED_HISTORY")
            relocations = by_name["renamed-module"]["exact_content_relocation_candidates"]
            self.assertEqual(len(relocations), 1)
            self.assertEqual((relocations[0]["from_path"], relocations[0]["to_path"]), ("engine.py", "modules/engine.py"))
            self.assertFalse(relocations[0]["rename_intent_proven"])
            self.assertEqual(
                winhide.run(
                    ["git", "-C", str(root), "merge-base", "--is-ancestor", integrated_tip, "main"]
                ).returncode, 0
            )


if __name__ == "__main__":
    unittest.main()
