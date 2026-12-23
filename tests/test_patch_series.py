import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import patch_series as ps
import restoration_architect as ra

GIT = ra.GIT


def git(cwd, *args, env=None):
    return ra._git(cwd, *args, env=env)


class PatchSeriesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ra-series-")
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        git(self.root, "init", "-q", "-b", "main", str(self.repo))
        for key, value in (("user.name", "T"), ("user.email", "t@example.invalid"),
                           ("commit.gpgsign", "false")):
            git(self.repo, "config", key, value)
        (self.repo / "base.txt").write_text("base\n", encoding="utf-8")
        git(self.repo, "add", "base.txt")
        git(self.repo, "commit", "-q", "-m", "base")
        self.baseline = git(self.repo, "rev-parse", "HEAD").stdout.decode().strip()

    def tearDown(self):
        self.tmp.cleanup()

    def branch(self, name, files):
        git(self.repo, "checkout", "-q", "-b", name, self.baseline)
        for path, text in files.items():
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            git(self.repo, "add", path)
        git(self.repo, "commit", "-q", "-m", name)
        head = git(self.repo, "rev-parse", "HEAD").stdout.decode().strip()
        git(self.repo, "checkout", "-q", "main")
        return {"branch": name, "head": head, "disposition": "restoration_candidate"}

    def synthesis(self, rows):
        return {"schema": ps.SYNTHESIS_SCHEMA, "baseline_branch": "main",
                "baseline_head": self.baseline, "branches": rows}

    def test_independent_series_is_validated_without_mutating_source(self):
        one = self.branch("one", {"one.txt": "one\n"})
        two = self.branch("two", {"two.txt": "two\n"})
        before = ra._fingerprint(self.repo)
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([one, two]),
                                   ["one", "two"], out,
                                   check=[sys.executable, "-c", "import pathlib,sys; sys.exit(0 if pathlib.Path('one.txt').exists() else 1)"])
        self.assertTrue(manifest["series_ok"])
        self.assertEqual(manifest["series"]["validated"], ["one", "two"])
        self.assertEqual([s["status"] for s in manifest["steps"]], ["verified", "verified"])
        self.assertFalse(manifest["invariants"]["source_repository_mutated"])
        self.assertEqual(manifest["invariants"]["source_fingerprint_before"], before[0])
        self.assertEqual(manifest["invariants"]["source_fingerprint_after"], before[0])
        self.assertEqual(ra._fingerprint(self.repo)[0], before[0])
        self.assertTrue((out / "steps" / "01-one.patch").exists())
        self.assertIn(b"two.txt", (out / "series.patch").read_bytes())
        self.assertTrue((out / "manifest.json").exists())
        self.assertTrue((out / "SERIES.md").exists())
        self.assertEqual(json.loads((out / "manifest.json").read_text())["schema"], ps.SCHEMA)

    def test_markdown_rendering_keeps_hostile_names_inert(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([one]), ["one"], out)
        poison = json.loads(json.dumps(manifest))
        evil = "x`<script>alert(1)</script>`|tail"
        poison["series"]["requested"] = [evil]
        poison["series"]["validated"] = [evil]
        poison["steps"][0]["branch"] = evil
        poison["steps"][0]["conflicts"] = ["a`<img src=x onerror=alert(1)>`|b"]
        poison["halted"] = {"step": 1, "branch": evil,
                            "reason": "halt <b>bad</b> [link](https://evil.example/x)"}
        rendered = ps.render_markdown(poison)
        # Untrusted reason text is HTML-escaped; names are fenced as code so
        # Markdown renderers cannot treat their angle brackets or pipes as markup.
        self.assertIn("halt &lt;b&gt;bad&lt;/b&gt;", rendered)
        self.assertIn("``x`<script>alert(1)</script>`\\|tail``", rendered)
        self.assertNotIn("| 1 | x`<script>", rendered)
        self.assertNotIn("`|tail", rendered)
        self.assertNotIn("[link](", rendered)

    def test_failed_check_halts_and_keeps_validated_prefix(self):
        one = self.branch("one", {"one.txt": "one\n"})
        two = self.branch("two", {"two.txt": "two\n"})
        out = self.root / "out"
        manifest = ps.build_series(
            self.repo, self.synthesis([one, two]), ["one", "two"], out,
            check=[sys.executable, "-c",
                   "import pathlib,sys; sys.exit(1 if pathlib.Path('two.txt').exists() else 0)"])
        self.assertFalse(manifest["series_ok"])
        self.assertEqual(manifest["series"]["validated"], ["one"])
        self.assertEqual([s["status"] for s in manifest["steps"]], ["verified", "check_failed"])
        self.assertEqual(manifest["halted"]["reason"], "check_failed")
        self.assertEqual(manifest["halted"]["branch"], "two")
        self.assertNotIn(b"two.txt", (out / "series.patch").read_bytes())

    def test_conflict_stops_series_and_aborts_merge(self):
        one = self.branch("one", {"same.txt": "one\n"})
        two = self.branch("two", {"same.txt": "two\n"})
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([one, two]),
                                   ["one", "two"], out)
        self.assertFalse(manifest["series_ok"])
        self.assertEqual(manifest["series"]["validated"], ["one"])
        self.assertEqual([s["status"] for s in manifest["steps"]], ["merged", "conflict"])
        self.assertEqual(manifest["steps"][1]["conflicts"], ["same.txt"])
        self.assertEqual(manifest["halted"]["reason"], "conflict")

    def test_spaced_conflict_path_is_not_whitespace_split_and_git_env_is_ignored(self):
        one = self.branch("one", {"dir/same file.txt": "one\n"})
        two = self.branch("two", {"dir/same file.txt": "two\n"})
        out = self.root / "out"
        with mock.patch.dict(os.environ, {"GIT_DIR": str(self.root / "not-a-repo.git")}):
            manifest = ps.build_series(self.repo, self.synthesis([one, two]),
                                       ["one", "two"], out)
        self.assertEqual(manifest["steps"][1]["status"], "conflict")
        self.assertEqual(manifest["steps"][1]["conflicts"], ["dir/same file.txt"])
        self.assertTrue((out / "steps" / "01-one.patch").exists())

    def test_already_contained_parent_is_not_merged_again(self):
        parent = self.branch("parent", {"parent.txt": "parent\n"})
        git(self.repo, "checkout", "-q", "-b", "child", parent["head"])
        (self.repo / "child.txt").write_text("child\n", encoding="utf-8")
        git(self.repo, "add", "child.txt")
        git(self.repo, "commit", "-q", "-m", "child")
        git(self.repo, "checkout", "-q", "main")
        child = {"branch": "child",
                 "head": git(self.repo, "rev-parse", "child").stdout.decode().strip(),
                 "disposition": "restoration_candidate"}
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([child, parent]),
                                   ["child", "parent"], out)
        self.assertTrue(manifest["series_ok"])
        self.assertEqual([s["status"] for s in manifest["steps"]],
                         ["merged", "already_contained"])
        self.assertEqual(manifest["series"]["validated"], ["child", "parent"])

    def test_refuses_branch_with_merge_commit(self):
        git(self.repo, "checkout", "-q", "-b", "side", self.baseline)
        (self.repo / "side.txt").write_text("side\n", encoding="utf-8")
        git(self.repo, "add", "side.txt")
        git(self.repo, "commit", "-q", "-m", "side")
        git(self.repo, "checkout", "-q", "main")
        (self.repo / "main.txt").write_text("main\n", encoding="utf-8")
        git(self.repo, "add", "main.txt")
        git(self.repo, "commit", "-q", "-m", "main")
        git(self.repo, "merge", "--no-ff", "-q", "side", "-m", "merge side")
        head = git(self.repo, "rev-parse", "HEAD").stdout.decode().strip()
        row = {"branch": "merged", "head": head,
               "disposition": "restoration_candidate"}
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([row]), ["merged"], out)
        self.assertFalse(manifest["series_ok"])
        self.assertEqual(manifest["steps"][0]["status"], "merge_head")
        self.assertEqual(manifest["halted"]["reason"], "merge_head")
        self.assertIsNone(manifest["series"]["mbox"])
        self.assertFalse((out / "series.mbox").exists())

    def test_refuses_cluster_branch_and_existing_output(self):
        one = self.branch("one", {"one.txt": "one\n"})
        row = dict(one, disposition="candidate_for_human_choice")
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([row]), ["one"], self.root / "out")
        existing = self.root / "existing"
        existing.mkdir()
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([one]), ["one"], existing)
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([one]), ["missing"], self.root / "out2")
        with self.assertRaises(ps.SeriesError):
            ps.load_synthesis(ROOT / "README.md")

    def test_check_unavailable_fails_closed(self):
        one = self.branch("one", {"one.txt": "one\n"})
        manifest = ps.build_series(self.repo, self.synthesis([one]), ["one"],
                                   self.root / "out",
                                   check=["definitely-not-a-real-command-xyz"])
        self.assertFalse(manifest["series_ok"])
        self.assertEqual(manifest["steps"][0]["status"], "check_failed")
        self.assertIn("unavailable", manifest["steps"][0]["check"]["error"])
        self.assertEqual(manifest["series"]["validated"], [])


if __name__ == "__main__":
    unittest.main()
