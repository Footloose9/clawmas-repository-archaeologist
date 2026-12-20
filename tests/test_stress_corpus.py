"""Tests for the locally generated hostile-repository stress corpus."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stress_corpus as sc


EXPECTED = {
    "spaces_unicode_path", "detached_head", "shallow_object_store",
    "broken_linked_worktree", "bare_repository", "empty_repository",
    "binary_blob_restoration", "many_branches_5",
}


class StressCorpusTests(unittest.TestCase):
    def test_build_creates_declared_hostile_shapes(self):
        with tempfile.TemporaryDirectory(prefix="ra-stress-build-") as td:
            work = Path(td) / "corpus"
            manifest = sc.build(work, many_branches=4)
            cases = {c["name"]: c for c in manifest["cases"]}
            self.assertEqual(set(cases), EXPECTED)
            self.assertTrue((work / "manifest.json").is_file())
            self.assertTrue(Path(cases["spaces_unicode_path"]["path"]).is_dir())
            broken = Path(cases["broken_linked_worktree"]["path"]) / ".git"
            self.assertTrue(broken.is_file())
            self.assertTrue(broken.read_text(encoding="utf-8").startswith("gitdir: "))
            shallow = Path(cases["shallow_object_store"]["path"]) / ".git" / "shallow"
            self.assertTrue(shallow.is_file())
            self.assertTrue((Path(cases["bare_repository"]["path"]) / "HEAD").is_file())
            many = Path(cases["many_branches_5"]["path"])
            self.assertEqual(cases["many_branches_5"]["branches"], 5)
            refs = sc._git(many, "for-each-ref", "--format=%(refname)", "refs/heads")
            self.assertEqual(len([line for line in refs.stdout.splitlines() if line]), 5)

    def test_run_reports_pass_and_never_mutates_sources(self):
        with tempfile.TemporaryDirectory(prefix="ra-stress-run-") as td:
            work = Path(td) / "corpus"
            out = Path(td) / "out"
            sc.build(work, many_branches=4)
            report = sc.run(work, out, timeout=120, restore_timeout=90)
            summary = report["summary"]
            self.assertEqual(summary["total"], len(EXPECTED))
            self.assertEqual(summary["failed"], 0, json.dumps(report, indent=2)[:2000])
            self.assertEqual(summary["passed"], len(EXPECTED))
            outcomes = {c["name"]: c["outcome"] for c in report["cases"]}
            self.assertEqual(outcomes["broken_linked_worktree"], "failed_closed")
            self.assertEqual(outcomes["bare_repository"], "skipped")
            self.assertEqual(outcomes["empty_repository"], "skipped")
            self.assertIn(outcomes["spaces_unicode_path"], ("analyzed+restored", "analyzed+restore_failed_closed"))
            for case in report["cases"]:
                self.assertTrue(case["passed"], case["name"])
                if "mutated" in case:
                    self.assertFalse(case["mutated"], case["name"])
            self.assertTrue((out / "stress_report.json").is_file())
            records = (out / "stress_records.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(records), len(EXPECTED))
            for line in records:
                self.assertIn("seconds", json.loads(line))


if __name__ == "__main__":
    unittest.main()
