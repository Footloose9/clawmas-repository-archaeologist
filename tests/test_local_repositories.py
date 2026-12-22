import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Tests for host-agnostic local Git repository support (console + corpus runner)."""
import importlib.util
import os
import shutil
import subprocess
import winhide
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

SPEC = importlib.util.spec_from_file_location("judge_console", os.path.join(TOOLS, "judge_console.py"))
jc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jc)
import run_local_corpus as rlc  # noqa: E402


def _git_bin():
    gitdir = jc._resolve_git_dir()
    if gitdir:
        candidate = os.path.join(gitdir, "git.exe" if os.name == "nt" else "git")
        if os.path.exists(candidate):
            return candidate
    return shutil.which("git") or "git"


def _git(cwd, *args):
    return winhide.run([_git_bin(), "-c", "safe.directory=*", "-c", "user.name=Test",
                           "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                           "-C", str(cwd)] + list(args),
                          capture_output=True, text=True, timeout=60)


def _make_repo(root, branch="main"):
    path = os.path.join(root, "sample repo")
    os.makedirs(path)
    _git(path, "init", "-q")
    _git(path, "checkout", "-q", "-b", branch)
    with open(os.path.join(path, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("hello\n")
    _git(path, "add", "README.md")
    r = _git(path, "commit", "-q", "-m", "initial")
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return path


class LocalRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ra-local-repo-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_inspect_local_repo_reads_local_refs_and_baseline(self):
        path = _make_repo(self.tmp, "main")
        _git(path, "branch", "feature/x")
        resolved, baseline, branches, head = jc._inspect_local_repo(path)
        self.assertEqual(os.path.normcase(str(resolved)), os.path.normcase(path))
        self.assertEqual(baseline, "main")
        self.assertEqual(head, "main")
        self.assertEqual(sorted(branches), ["feature/x", "main"])

    def test_inspect_local_repo_falls_back_to_master_then_current_branch(self):
        path = _make_repo(self.tmp, "trunk")
        _, baseline, branches, head = jc._inspect_local_repo(path)
        self.assertEqual(baseline, "trunk")
        self.assertEqual(head, "trunk")
        self.assertIn("trunk", branches)

    def test_inspect_local_repo_rejects_non_repository(self):
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        for bad in (plain, os.path.join(self.tmp, "missing"), "", "   "):
            with self.assertRaises(ValueError):
                jc._inspect_local_repo(bad)

    def test_baseline_for_never_assumes_main(self):
        self.assertEqual(rlc.baseline_for({"names": ["main", "dev"], "head": "dev"}), "main")
        self.assertEqual(rlc.baseline_for({"names": ["master"], "head": "master"}), "master")
        self.assertEqual(rlc.baseline_for({"names": ["zeta", "alpha"], "head": "alpha"}), "alpha")
        self.assertEqual(rlc.baseline_for({"names": ["zeta", "alpha"], "head": ""}), "alpha")
        self.assertIsNone(rlc.baseline_for({"names": [], "head": ""}))

    def test_select_collapses_duplicate_copies_and_skips_excluded_paths(self):
        a = r"C:\work\proj-a"
        b = r"C:\work\longer\copy\proj-b"
        probes = {
            a: {"valid": True, "branches": 2, "names": ["main", "x"], "head": "main", "bare": False, "sig": "same"},
            b: {"valid": True, "branches": 2, "names": ["main", "x"], "head": "main", "bare": False, "sig": "same"},
            r"C:\work\.codex\worktree": {"valid": True, "branches": 2, "names": ["main"], "head": "main", "bare": False, "sig": "other"},
        }
        chosen, out = rlc.select(list(probes), 1, None, probes)
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0]["path"], a)
        self.assertEqual(chosen[0]["copies"], 2)
        self.assertEqual(chosen[0]["baseline"], "main")
        self.assertIn(r"C:\work\.codex\worktree", out)


if __name__ == "__main__":
    unittest.main()
