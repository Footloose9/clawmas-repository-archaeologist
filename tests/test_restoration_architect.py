import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Tests for the restoration architect: the Yang that acts on verified fossils."""
import hashlib
import json
import os
import subprocess
import winhide
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_judge_ground_truth import create as create_fixture
from recoverable_run import run as record_bundle, committed_bundle_path
from restoration_architect import build_restoration, render_markdown, _candidate_diff, _classify
from test_archaeologist_adversarial import git


def _encode_json(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _source_state(repo):
    refs = winhide.run(["git", "-C", str(repo), "for-each-ref",
                           "--format=%(refname) %(objectname)"], capture_output=True).stdout
    head = winhide.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True).stdout
    status = winhide.run(["git", "-C", str(repo), "status", "--porcelain",
                             "--untracked-files=all"], capture_output=True).stdout
    return hashlib.sha256(b"\0".join((refs, head, status))).hexdigest()


class RestorationArchitectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repository"
        create_fixture(self.repo)
        self.bundle = self.root / "out" / "evidence"
        self.bundle.parent.mkdir(parents=True, exist_ok=True)
        record_bundle(self.repo, self.bundle)
        self.state_before = _source_state(self.repo)

    def _restore(self, name="restored", **kwargs):
        return build_restoration(self.repo, self.bundle, self.root / name, **kwargs)

    def test_classify_deletion_blocks_content_equivalent_archive(self):
        record = {
            "observed_file_changes": [
                {"path": "copy.txt", "status": "content_already_in_baseline"}],
            "missing_from_branch_tree": ["del.txt"],
            "branch_unique_commit_ids": ["c1"],
            "recovery_review_gate": "MANUAL_REVIEW_OF_UNMERGED_HISTORY",
        }
        disposition, reason, flags = _classify(record, {})
        self.assertEqual(disposition, "restoration_candidate")
        self.assertEqual(reason, "unique_commits_absent_from_baseline")
        self.assertEqual(flags, [])

    def test_classify_unrelated_history_is_human_choice(self):
        record = {
            "observed_file_changes": [
                {"path": "only.txt", "status": "new_content"}],
            "missing_from_branch_tree": [],
            "branch_unique_commit_ids": ["c1"],
            "recovery_review_gate": "MANUAL_REVIEW_OF_UNRELATED_HISTORY",
        }
        disposition, reason, flags = _classify(record, {})
        self.assertEqual(disposition, "candidate_for_human_choice")
        self.assertEqual(reason, "unrelated_history_requires_review")
        self.assertIn("unrelated_history", flags)

    def test_candidate_diff_refuses_unrelated_history(self):
        repo = self.root / "unrelated"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        # CI runners do not inherit a global Git identity; this fixture must be
        # self-contained so the test fails for the behaviour it tests, not for
        # missing author metadata.
        git(repo, "config", "user.name", "Clawmas Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        (repo / "a.txt").write_text("a\n", encoding="utf-8")
        git(repo, "add", "a.txt")
        git(repo, "commit", "-q", "-m", "a")
        base = git(repo, "rev-parse", "HEAD").strip()
        git(repo, "checkout", "-q", "--orphan", "other")
        (repo / "b.txt").write_text("b\n", encoding="utf-8")
        git(repo, "add", "b.txt")
        git(repo, "commit", "-q", "-m", "b")
        head = git(repo, "rev-parse", "HEAD").strip()
        self.assertEqual(_candidate_diff(repo, base, head), (None, b""))

    def test_plan_distils_every_fossil_and_preserves_source(self):
        manifest, validation_ok = self._restore()
        self.assertTrue(validation_ok)
        self.assertEqual(manifest["schema"], "clawmas.archaeologist.restoration.v1")
        self.assertEqual(len(manifest["entries"]), 10)
        by_branch = {e["branch"]: e for e in manifest["entries"]}
        self.assertEqual(by_branch["unique-feature"]["disposition"], "restoration_candidate")
        self.assertEqual(by_branch["same-path-conflict"]["disposition"], "restoration_candidate")
        self.assertEqual(by_branch["diverged-feature"]["disposition"], "requires_human_merge_resolution")
        self.assertEqual(by_branch["diverged-feature"]["conflict_paths"], ["src/core.py"])
        self.assertEqual(by_branch["parallel-alt-a"]["disposition"], "candidate_for_human_choice")
        self.assertEqual(by_branch["parallel-alt-b"]["disposition"], "candidate_for_human_choice")
        self.assertEqual(by_branch["exact-duplicate"]["disposition"], "archive_content_equivalent")
        self.assertEqual(by_branch["same-head"]["disposition"], "archive_no_restoration")
        # Parallel alternatives are never collapsed automatically.
        device = manifest["integration"]
        self.assertEqual(sorted(device["integrated_branches"]), ["same-path-conflict", "unique-feature"])
        self.assertEqual(sorted(device["changed_files"]), ["features/search.py", "src/core.py"])
        for entry in manifest["entries"]:
            if entry["disposition"] == "candidate_for_human_choice":
                self.assertIsNone(entry["integration_commit"])
                self.assertTrue((self.root / "restored" / entry["patch"]).is_file())
        self.assertTrue((self.root / "restored" / device["patch"]).is_file())
        brief = (self.root / "restored" / "RESTORATION.md").read_text(encoding="utf-8")
        self.assertIn("does not prove interchangeability or rename intent.", brief)
        self.assertFalse(any(line.endswith(" or ") for line in brief.splitlines()))
        # The source repository was not mutated.
        self.assertEqual(_source_state(self.repo), self.state_before)
        self.assertFalse((self.repo / "restored").exists())
        self.assertFalse(manifest["invariants"]["auto_merge_in_source"])
        self.assertFalse(manifest["invariants"]["auto_delete_in_source"])
        self.assertEqual(manifest["invariants"]["source_fingerprint_before"],
                         manifest["invariants"]["source_fingerprint_after"])

    def test_markdown_rendering_keeps_hostile_names_inert(self):
        manifest, _ = self._restore()
        poison = json.loads(json.dumps(manifest))
        evil = "x`<script>alert(1)</script>`|tail"
        poison["entries"][0]["branch"] = evil
        poison["entries"][0]["reason"] = (
            "bad <img src=x onerror=alert(1)> "
            "[click](https://evil.example/x) ![pixel](https://evil.example/p.png) "
            "**bold** _em_ ~strike~ `tick`"
        )
        if poison.get("validation"):
            poison["validation"]["command"] = ["run", evil]
        brief = render_markdown(poison)
        # Untrusted reason text is HTML-escaped; names are fenced as code so
        # Markdown renderers cannot treat their angle brackets or pipes as markup.
        self.assertIn("bad &lt;img src=x onerror=alert(1)&gt;", brief)
        self.assertIn("``x`<script>alert(1)</script>`\\|tail``", brief)
        self.assertNotIn("| x`<script>", brief)
        self.assertNotIn("`|tail", brief)
        self.assertNotIn("[click](", brief)
        self.assertNotIn("![pixel](", brief)
        self.assertNotIn("**bold**", brief)
        self.assertNotIn("~strike~", brief)

    def test_cumulative_patch_reproduces_integrated_tree(self):
        manifest, _ = self._restore()
        device = manifest["integration"]
        patch = self.root / "restored" / device["patch"]
        clone = self.root / "apply-check"
        winhide.run(["git", "clone", "--quiet", "--no-hardlinks", str(self.repo), str(clone)], check=True)
        git(clone, "checkout", "--quiet", device["base"])
        winhide.run(["git", "-C", str(clone), "apply", str(patch)], check=True)
        git(clone, "add", "-A")
        tree = winhide.run(["git", "-C", str(clone), "write-tree"],
                              capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(tree, device["tree"])
        self.assertTrue((clone / "features" / "search.py").is_file())

    def _forge_gate(self):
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

    def test_forged_bundle_is_refused_before_any_output(self):
        self._forge_gate()
        with self.assertRaisesRegex(ValueError, "live re-derivation"):
            self._restore("restored-forged")
        self.assertFalse((self.root / "restored-forged").exists())
        self.assertEqual(_source_state(self.repo), self.state_before)

    def test_output_must_be_separate_from_source(self):
        with self.assertRaisesRegex(ValueError, "separate from source"):
            build_restoration(self.repo, self.bundle, self.repo / "restored")
        with self.assertRaisesRegex(ValueError, "restoration/"):
            self._restore("bad-branch", branch="main")
        self.assertEqual(_source_state(self.repo), self.state_before)

    def test_dotdot_output_inside_source_from_parent_is_refused(self):
        old = os.getcwd()
        os.chdir(self.repo.parent)
        try:
            with self.assertRaisesRegex(ValueError, "separate from source"):
                build_restoration(self.repo, self.bundle,
                                  Path("trap") / ".." / self.repo.name / "plan")
        finally:
            os.chdir(old)
        self.assertFalse((self.repo / "plan").exists())
        self.assertEqual(_source_state(self.repo), self.state_before)

    def test_validation_command_runs_against_restored_clone(self):
        ok_cmd = [sys.executable, "-c",
                  "import pathlib,sys; sys.exit(0 if pathlib.Path('features/search.py').is_file() else 4)"]
        manifest, ok = self._restore("restored-ok", check=ok_cmd)
        self.assertTrue(ok)
        self.assertTrue(manifest["validation"]["ok"])
        self.assertEqual(manifest["validation"]["rc"], 0)
        fail_cmd = [sys.executable, "-c", "import sys; sys.exit(7)"]
        manifest2, ok2 = self._restore("restored-fail", check=fail_cmd)
        self.assertFalse(ok2)
        self.assertEqual(manifest2["validation"]["rc"], 7)
        self.assertEqual(_source_state(self.repo), self.state_before)

    def test_classify_never_auto_decides_equivalent_content_or_alternatives(self):
        alt = {"x": [{"interchangeability_proven": False}]}
        record = {"branch": "x", "recovery_review_gate": "MANUAL_REVIEW_OF_UNMERGED_HISTORY",
                  "classification": "distinct_from_baseline",
                  "branch_unique_commit_ids": ["a" * 40],
                  "observed_file_changes": [{"status": "new_content", "path": "p.py"}]}
        self.assertEqual(_classify(record, alt)[0], "candidate_for_human_choice")
        dup = dict(record, observed_file_changes=[{"status": "content_already_in_baseline", "path": "p.py"}],
                   exact_content_relocation_candidates=[])
        self.assertEqual(_classify(dup, {})[0], "archive_content_equivalent")
        self.assertEqual(_classify({**record, "recovery_review_gate": "NO_RECOVERY_REQUIRED_BY_ANCESTRY"}, {})[0],
                         "archive_no_restoration")

    def test_classify_incomplete_history_is_not_archived(self):
        record = {"branch": "x", "recovery_review_gate": "MANUAL_REVIEW_INCOMPLETE_HISTORY",
                  "classification": "distinct_from_baseline",
                  "branch_unique_commit_ids": [], "observed_file_changes": []}
        disposition, reason, flags = _classify(record, {})
        self.assertEqual(disposition, "candidate_for_human_choice")
        self.assertEqual(reason, "incomplete_history_requires_review")
        self.assertEqual(flags, ["incomplete_history"])


class CandidatePatchIsolationTests(unittest.TestCase):
    """A candidate branched behind the baseline must not carry baseline history."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_candidate_patch_is_isolated_from_main_history(self):
        root = Path(self.tmp.name) / "isolated"
        repo = root / "repo"
        repo.mkdir(parents=True)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Clawmas Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        (repo / "base.txt").write_text("base\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD")

        git(repo, "checkout", "-qb", "candidate", base)
        (repo / "candidate.txt").write_text("candidate\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "candidate")

        git(repo, "checkout", "-q", "main")
        (repo / "main.txt").write_text("main\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "main")

        git(repo, "checkout", "-qb", "alt", "main")
        (repo / "candidate.txt").write_text("candidate\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "parallel candidate")

        bundle = root / "bundle"
        record_bundle(repo, bundle)
        manifest, ok = build_restoration(repo, bundle, root / "out")
        self.assertTrue(ok)
        candidates = {e["branch"]: e for e in manifest["entries"]
                      if e["disposition"] == "candidate_for_human_choice"}
        self.assertEqual(set(candidates), {"candidate", "alt"})
        for name, entry in candidates.items():
            patch_path = root / "out" / entry["patch"]
            patch = patch_path.read_text(encoding="utf-8", errors="replace")
            self.assertIn("candidate.txt", patch)
            self.assertNotIn("main.txt", patch)
            merge_base = git(repo, "merge-base", "main", name)
            expected = git(repo, "diff", "--binary", f"{merge_base}...{name}")
            self.assertEqual(patch.strip(), expected.strip())


class SpacedPathRegressionTests(unittest.TestCase):
    """NUL-delimited Git paths and inherited-Git isolation are part of the contract."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        repo = root / "spaced repo"
        (repo / "dir").mkdir(parents=True)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Clawmas Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        (repo / "dir" / "base file.txt").write_text("base\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base")
        base = git(repo, "rev-parse", "HEAD")

        git(repo, "checkout", "-qb", "feature", base)
        (repo / "dir" / "base file.txt").write_text("feature\n")
        (repo / "dir" / "new file.txt").write_text("new\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "feature")

        git(repo, "checkout", "-qb", "candidate", base)
        (repo / "dir" / "candidate file.txt").write_text("candidate\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "candidate")

        git(repo, "checkout", "-qb", "first", base)
        (repo / "dir" / "shared file.txt").write_text("one\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "first")

        git(repo, "checkout", "-qb", "second", base)
        (repo / "dir" / "shared file.txt").write_text("two\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "second")

        git(repo, "checkout", "-q", "main")
        (repo / "dir" / "main file.txt").write_text("main\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "main advance")

        git(repo, "checkout", "-qb", "alt", "main")
        (repo / "dir" / "candidate file.txt").write_text("candidate\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "parallel candidate")

        git(repo, "checkout", "-qb", "conflict", "main")
        (repo / "dir" / "main file.txt").write_text("conflicting\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "conflict")
        git(repo, "checkout", "-q", "main")

        self.repo = repo
        self.root = root
        self.bundle = root / "bundle"
        record_bundle(repo, self.bundle)
        self.state_before = _source_state(repo)

    def test_spaced_paths_stay_exact_and_git_environment_is_isolated(self):
        import os
        saved = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
        os.environ["GIT_DIR"] = str(self.root / "must-not-be-used.git")
        os.environ["GIT_WORK_TREE"] = str(self.root / "must-not-be-used")
        os.environ["GIT_INDEX_FILE"] = str(self.root / "must-not-be-used.index")
        try:
            manifest, ok = build_restoration(self.repo, self.bundle, self.root / "out")
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.assertTrue(ok)
        entries = {e["branch"]: e for e in manifest["entries"]}

        feature = entries["feature"]
        self.assertEqual(feature["disposition"], "restoration_candidate")
        self.assertEqual(feature["files"], ["dir/base file.txt", "dir/new file.txt"])

        conflict = entries["conflict"]
        self.assertEqual(conflict["disposition"], "restoration_candidate")

        for name in ("candidate", "alt"):
            self.assertEqual(entries[name]["disposition"], "candidate_for_human_choice")
            self.assertEqual(entries[name]["files"], ["dir/candidate file.txt"])

        integration = manifest["integration"]
        self.assertIn("dir/base file.txt", integration["changed_files"])
        self.assertIn("dir/new file.txt", integration["changed_files"])
        self.assertEqual(integration["changed_files"], sorted(integration["changed_files"]))
        self.assertIn("feature", integration["integrated_branches"])
        self.assertEqual(_source_state(self.repo), self.state_before)


if __name__ == "__main__":
    unittest.main()
