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


def git(cwd, *args, env=None, check=True):
    return ra._git(cwd, *args, env=env, check=check)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ra-guard-")
        self.addCleanup(self.tmp.cleanup)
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

    def branch(self, name, files, raw=False):
        git(self.repo, "checkout", "-q", "-b", name, self.baseline)
        for path, payload in files.items():
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if raw:
                target.write_bytes(payload)
            else:
                target.write_text(payload, encoding="utf-8")
            git(self.repo, "add", path)
        git(self.repo, "commit", "-q", "-m", name)
        head = git(self.repo, "rev-parse", "HEAD").stdout.decode().strip()
        git(self.repo, "checkout", "-q", "main")
        return {"branch": name, "head": head, "disposition": "restoration_candidate"}

    def synthesis(self, rows, baseline=None):
        return {"schema": ps.SYNTHESIS_SCHEMA, "baseline_branch": "main",
                "baseline_head": baseline or self.baseline, "branches": rows}


class CoreGuardTests(GuardTests):
    def test_git_failures_are_wrapped_as_value_errors(self):
        repo = self.root / "wrap"
        repo.mkdir()
        with mock.patch.object(ra.winhide, "run", side_effect=subprocess.TimeoutExpired("git", 180)):
            with self.assertRaisesRegex(ValueError, "timed out after 180s"):
                ra._git(repo, "status")
        with mock.patch.object(ra.winhide, "run", side_effect=OSError("missing git")):
            with self.assertRaisesRegex(ValueError, "could not start"):
                ra._git(repo, "status")

    def test_restoration_refuses_existing_output_before_reading_bundle(self):
        output = self.root / "already-there"
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "output already exists"):
            ra.build_restoration(self.repo, self.root / "no-such-bundle", output)


class FingerprintTests(GuardTests):
    def test_fingerprint_tracks_tracked_and_untracked_content(self):
        repo = self.root / "fp"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.name", "T")
        git(repo, "config", "user.email", "t@example.invalid")
        (repo / "a.txt").write_text("one\n", encoding="utf-8")
        git(repo, "add", "a.txt")
        git(repo, "commit", "-q", "-m", "init")
        stable = ra._fingerprint(repo)[0]
        self.assertEqual(ra._fingerprint(repo)[0], stable)
        (repo / "untracked.bin").write_bytes(b"\x00first")
        first = ra._fingerprint(repo)[0]
        self.assertNotEqual(first, stable)
        (repo / "untracked.bin").write_bytes(b"\x00second")
        self.assertNotEqual(ra._fingerprint(repo)[0], first)
        (repo / "untracked.bin").unlink()
        (repo / "a.txt").write_text("one\ntwo\n", encoding="utf-8")
        self.assertNotEqual(ra._fingerprint(repo)[0], stable)

    def test_clean_env_drops_ambient_git_configuration(self):
        with mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "1", "GIT_EXTERNAL_DIFF": "evil"}, clear=False):
            env = ra._clean_git_env()
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertNotIn("GIT_EXTERNAL_DIFF", env)
        self.assertEqual(env.get("GIT_CONFIG_NOSYSTEM"), "1")
        self.assertEqual(env.get("GIT_CONFIG_GLOBAL"), os.devnull)
        self.assertEqual(env.get("GIT_CONFIG_SYSTEM"), os.devnull)
        self.assertEqual(env.get("GIT_ATTR_NOSYSTEM"), "1")

    def test_full_head_accepts_only_full_sha1_or_sha256(self):
        self.assertTrue(ra._is_full_head("a" * 40))
        self.assertTrue(ra._is_full_head("0" * 64))
        for bad in ("main", "--help", "a" * 39, "a" * 41, "A" * 40, None, 12):
            self.assertFalse(ra._is_full_head(bad))


class SeriesGuardTests(GuardTests):
    def test_load_synthesis_rejects_non_object_and_non_string_baseline(self):
        path = self.root / "synth.json"
        path.write_text("[]", encoding="utf-8")
        with self.assertRaises(ps.SeriesError):
            ps.load_synthesis(path)
        path.write_text(json.dumps({"schema": ps.SYNTHESIS_SCHEMA, "baseline_head": 5, "branches": []}), encoding="utf-8")
        with self.assertRaises(ps.SeriesError):
            ps.load_synthesis(path)

    def test_rejects_malformed_rows_and_invalid_names_before_touching_output(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "never"
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([one, one]), ["one"], out)
        bad_name = dict(one, branch="bad name")
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([bad_name]), ["bad name"], out)
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([one]), ["one"], out, branch="features/x")
        self.assertFalse(out.exists())

    def test_rejects_short_option_like_or_missing_heads(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "never"
        for head in ("main", "--output=x", "a" * 40):
            row = dict(one, head=head)
            with self.assertRaises(ps.SeriesError):
                ps.build_series(self.repo, self.synthesis([row]), ["one"], out)
        with self.assertRaises(ps.SeriesError):
            ps.build_series(self.repo, self.synthesis([one], baseline="b" * 40), ["one"], out)
        self.assertFalse(out.exists())

    def test_clone_failure_leaves_no_output_or_parent(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "missing-parent" / "out"
        real = ps.winhide.run

        def fake(command, **kwargs):
            if "clone" in command:
                return subprocess.CompletedProcess(command, 1, b"", b"clone refused")
            return real(command, **kwargs)

        with mock.patch.object(ps.winhide, "run", side_effect=fake):
            with self.assertRaises(ps.SeriesError):
                ps.build_series(self.repo, self.synthesis([one]), ["one"], out)
        self.assertFalse(out.exists())
        self.assertFalse(out.parent.exists())

    def test_source_change_aborts_before_publishing(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "out"
        with mock.patch.object(ps.ra, "_fingerprint", side_effect=[("before", self.baseline), ("after", self.baseline)]):
            with self.assertRaises(ps.SeriesError):
                ps.build_series(self.repo, self.synthesis([one]), ["one"], out)
        self.assertFalse(out.exists())

    def test_publish_failure_removes_partial_output(self):
        one = self.branch("one", {"one.txt": "one\n"})
        out = self.root / "out"
        with mock.patch.object(ps.shutil, "copytree", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                ps.build_series(self.repo, self.synthesis([one]), ["one"], out)
        self.assertFalse(out.exists())

    def test_binary_patch_preserves_bytes(self):
        payload = b"\x00\x01\xff\xfe binary\r\n"
        one = self.branch("bin", {"blob.bin": payload}, raw=True)
        out = self.root / "out"
        manifest = ps.build_series(self.repo, self.synthesis([one]), ["bin"], out)
        self.assertTrue(manifest["series_ok"])
        self.assertIn(b"GIT binary patch", (out / "series.patch").read_bytes())
        check = self.root / "apply"
        subprocess.run([ra.GIT, "clone", "--quiet", "--no-hardlinks", str(self.repo), str(check)], check=True)
        git(check, "checkout", "--quiet", self.baseline)
        git(check, "apply", "--binary", str(out / "series.patch"))
        self.assertEqual((check / "blob.bin").read_bytes(), payload)


class PathContainmentTests(unittest.TestCase):
    def test_dotdot_output_is_normalised_before_the_separation_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "repo"
            (repo / "sub").mkdir(parents=True)
            previous = os.getcwd()
            try:
                os.chdir(root)
                resolved = ra._resolve_new_path("scratch/../repo/plan")
                self.assertEqual(resolved, repo / "plan")
                self.assertTrue(resolved == repo or repo in resolved.parents)

                os.chdir(repo / "sub")
                outside = ra._resolve_new_path("../../outside")
                self.assertEqual(outside, root / "outside")
                self.assertNotIn(repo, outside.parents)
            finally:
                os.chdir(previous)

    def test_duplicate_candidate_names_get_unique_patch_files(self):
        used = set()
        first = ra._claim_patch_name(used, "candidate-feature.patch")
        second = ra._claim_patch_name(used, "candidate-feature.patch")
        self.assertEqual(first, "candidate-feature.patch")
        self.assertEqual(second, "candidate-feature-2.patch")
        self.assertEqual(len({first, second}), 2)


if __name__ == "__main__":
    unittest.main()
