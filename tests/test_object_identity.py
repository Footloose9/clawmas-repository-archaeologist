import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from archaeologist_v2 import analyze
import test_archaeologist_adversarial as fixtures
from test_archaeologist_adversarial import git
import unittest


class ObjectIdentityTests(unittest.TestCase):
    setUp = fixtures.AdversarialAncestryTests.setUp
    tearDown = fixtures.AdversarialAncestryTests.tearDown

    def case(self, name):
        return next(b for b in analyze(self.repo)["branches"] if b["branch"] == name)

    def test_inherited_git_dir_isolated(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"GIT_DIR": str(self.repo / "missing.git")}):
            self.assertEqual(analyze(self.repo)["baseline_head"], self.root)

    def test_replacement_objects_ignored(self):
        git(self.repo, "switch", "-c", "changed")
        (self.repo / "base.txt").write_text("replacement")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "replacement")
        replacement = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "replace", self.root, replacement)
        report = analyze(self.repo)
        self.assertEqual(report["baseline_head"], self.root)
        self.assertEqual(report["branches"][0]["classification"], "distinct_from_baseline")

    def test_grafts_rejected(self):
        graft = self.repo / ".git" / "info" / "grafts"
        graft.write_text(self.root + "\n")
        with self.assertRaisesRegex(ValueError, "grafted"):
            analyze(self.repo)

    def test_mode_only(self):
        git(self.repo, "switch", "-c", "mode")
        git(self.repo, "update-index", "--chmod=+x", "base.txt")
        git(self.repo, "commit", "-m", "mode only")
        c = self.case("mode")
        f = c["observed_file_changes"][0]
        self.assertEqual(f["git_object"]["oid"], f["baseline_object"]["oid"])
        self.assertEqual(f["git_object"]["mode"], "100755")
        self.assertEqual(c["classification"], "distinct_from_baseline")

    def test_gitlink(self):
        git(self.repo, "switch", "-c", "gitlink")
        git(self.repo, "update-index", "--add", "--cacheinfo", "160000," + self.root + ",dependency")
        git(self.repo, "commit", "-m", "gitlink")
        f = self.case("gitlink")["observed_file_changes"][0]
        self.assertEqual(f["git_object"]["kind"], "commit")
        self.assertEqual(f["git_object"]["oid"], self.root)
        self.assertIsNone(f["sha256"])

    def test_multiple_merge_bases(self):
        tree = git(self.repo, "rev-parse", "HEAD^{tree}")
        a = git(self.repo, "commit-tree", tree, "-p", self.root, "-m", "A")
        b = git(self.repo, "commit-tree", tree, "-p", self.root, "-m", "B")
        left = git(self.repo, "commit-tree", tree, "-p", a, "-p", b, "-m", "left")
        right = git(self.repo, "commit-tree", tree, "-p", b, "-p", a, "-m", "right")
        git(self.repo, "update-ref", "refs/heads/main", left)
        git(self.repo, "update-ref", "refs/heads/criss-cross", right)
        c = self.case("criss-cross")
        self.assertEqual(set(c["merge_bases"]), {a, b})
        self.assertIsNone(c["merge_base"])
        self.assertEqual(c["lineage"]["tip_commits_not_reachable_from_baseline"], [right])

    def test_symlink_type_transition(self):
        git(self.repo, "switch", "-c", "link")
        oid = git(self.repo, "rev-parse", "HEAD:base.txt")
        git(self.repo, "update-index", "--cacheinfo", "120000," + oid + ",base.txt")
        git(self.repo, "commit", "-m", "link mode")
        f = self.case("link")["observed_file_changes"][0]
        self.assertEqual(f["git_object"]["mode"], "120000")
        self.assertEqual(f["baseline_object"]["mode"], "100644")
        self.assertEqual(f["git_object"]["oid"], oid)

    def test_shallow_history_partial_census(self):
        import subprocess
        clone = self.repo.parent / "shallow"
        command = ["git", "-C", str(self.repo), "clone", "--depth", "1", "--no-local",
                   str(self.repo), str(clone)]
        try:
            git(self.repo, "clone", "--depth", "1", "--no-local", str(self.repo), str(clone))
        except subprocess.CalledProcessError as exc:
            self.fail("shallow clone failed (exit %s): %r\nstdout: %s\nstderr: %s" % (
                exc.returncode, command, exc.stdout, exc.stderr))
        git(clone, "branch", "same-tip")
        report = analyze(clone)
        self.assertFalse(report["ancestry_complete"])
        self.assertEqual(report["branches"][0]["recovery_review_gate"],
                         "MANUAL_REVIEW_INCOMPLETE_HISTORY")
        self.assertFalse(report["branches"][0]["auto_delete_authorized"])

    def test_cross_branch_equivalence(self):
        for name in ("parallel-a", "parallel-b"):
            git(self.repo, "switch", "-c", name, "main")
            (self.repo / (name + ".txt")).write_text("identical payload")
            git(self.repo, "add", ".")
            git(self.repo, "commit", "-m", name)
        groups = analyze(self.repo)["cross_branch_content_equivalence"]
        self.assertEqual(len(groups), 1)
        self.assertEqual({x["branch"] for x in groups[0]["occurrences"]},
                         {"parallel-a", "parallel-b"})
        self.assertFalse(groups[0]["independent_origin_proven"])
        self.assertFalse(groups[0]["interchangeability_proven"])

    def test_snapshot_equivalence_includes_unchanged(self):
        git(self.repo, "branch", "same-tip")
        report = analyze(self.repo)
        groups = report["snapshot_content_equivalence"]
        self.assertEqual(len(groups), 1)
        self.assertEqual({x["branch"] for x in groups[0]["occurrences"]},
                         {"main", "same-tip"})
        self.assertFalse(groups[0]["historical_equivalence_proven"])
        self.assertEqual(report["cross_branch_content_equivalence"], [])

    def test_ref_change_detected(self):
        import archaeologist as engine
        from unittest.mock import patch
        original = engine.tree
        def changed(repo, ref):
            git(repo, "branch", "concurrent-ref")
            return original(repo, ref)
        with patch.object(engine, "tree", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "references changed"):
                analyze(self.repo)

    def test_blob_cache(self):
        import archaeologist as engine
        from unittest.mock import patch
        for name in ("cache-a", "cache-b"):
            git(self.repo, "switch", "-c", name, "main")
            (self.repo / "copy.txt").write_text("shared payload")
            git(self.repo, "add", ".")
            git(self.repo, "commit", "-m", name)
        with patch.object(engine, "digest_blob", wraps=engine.digest_blob) as digest:
            analyze(self.repo)
            ids = [call.args[1] for call in digest.call_args_list]
            self.assertEqual(len(ids), 2)
            self.assertEqual(len(ids), len(set(ids)))

    def test_ambiguous_tag_and_branch(self):
        git(self.repo, "tag", "main")
        git(self.repo, "update-ref", "refs/heads/other", self.root)
        git(self.repo, "update-ref", "refs/tags/other", self.root)
        report = analyze(self.repo)
        self.assertEqual(report["baseline_branch"], "main")
        self.assertEqual(report["branches"][0]["branch"], "other")

    def test_linked_worktree_census_and_identity(self):
        from execution_receipt import repository_identity
        linked = self.repo.parent / "linked"
        git(self.repo, "worktree", "add", "-b", "linked", str(linked))
        before = git(self.repo, "status", "--porcelain")
        report = analyze(linked)
        self.assertEqual(report["repository_layout"]["kind"], "linked_worktree")
        self.assertFalse(report["working_tree_content_censused"])
        self.assertEqual(report["branch_count_excluding_baseline"], 1)
        self.assertEqual(report["branches"][0]["branch"], "linked")
        self.assertEqual(report["branches"][0]["lineage"]["classification"], "same_head")
        identity = repository_identity(linked)
        self.assertNotEqual(identity["git_metadata"], identity["git_common_metadata"])
        self.assertEqual(identity["repository_layout"]["git_common_dir"],
                         str((self.repo / ".git").resolve()))
        self.assertEqual(before, git(self.repo, "status", "--porcelain"))

    def test_linked_worktree_uncommitted_state_not_misrepresented(self):
        linked = self.repo.parent / "linked"
        git(self.repo, "worktree", "add", "-b", "linked", str(linked))
        (linked / "private-uncommitted.txt").write_text("not Git history")
        status_before = git(linked, "status", "--porcelain")
        report = analyze(linked)
        self.assertFalse(report["working_tree_content_censused"])
        self.assertEqual(git(linked, "status", "--porcelain"), status_before)
        self.assertNotIn("private-uncommitted.txt", str(report))

    def test_linked_worktree_backlink_mismatch_rejected(self):
        linked = self.repo.parent / "linked"
        git(self.repo, "worktree", "add", "-b", "linked", str(linked))
        meta = Path(git(linked, "rev-parse", "--absolute-git-dir"))
        (meta / "gitdir").write_text(str(self.repo / ".git"))
        with self.assertRaisesRegex(ValueError, "backlink mismatch"):
            analyze(linked)

    def test_missing_blob_fails_closed(self):
        import subprocess
        oid = git(self.repo, "rev-parse", "HEAD:base.txt")
        blob = self.repo / ".git" / "objects" / oid[:2] / oid[2:]
        blob.rename(blob.with_suffix(".quarantined"))
        with self.assertRaises(subprocess.CalledProcessError):
            analyze(self.repo)

    def test_unrelated(self):
        git(self.repo, "switch", "--orphan", "unrelated")
        (self.repo / "other.txt").write_text("independent")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "independent root")
        c = self.case("unrelated")
        self.assertEqual(c["merge_bases"], [])
        self.assertEqual(c["recovery_review_gate"], "MANUAL_REVIEW_OF_UNRELATED_HISTORY")
        self.assertEqual(c["lineage"]["tip_commit_not_reachable_count"], 1)
