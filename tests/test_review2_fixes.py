import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Regression tests for the second adversarial review round."""
import http.server
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import judge_console
import openshell_egress_witness
import ra_cli
import repo_scope
import winhide


def git(cwd, *args):
    p = winhide.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise AssertionError(p.stderr)
    return p.stdout.strip()


def make_repo(root, branch):
    root.mkdir()
    git(root, "init", "-q")
    git(root, "symbolic-ref", "HEAD", "refs/heads/" + branch)
    (root / "a.txt").write_text("base\n", encoding="utf-8")
    git(root, "add", "a.txt")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
        "commit", "-q", "-m", "base")
    return root


class BaselineResolutionTests(unittest.TestCase):
    def test_master_repository_defaults_to_master(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            self.assertEqual(repo_scope.resolve_baseline(r), "master")

    def test_main_wins_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            git(r, "branch", "main")
            self.assertEqual(repo_scope.resolve_baseline(r), "main")

    def test_explicit_baseline_is_honoured_and_validated(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            git(r, "branch", "release")
            self.assertEqual(repo_scope.resolve_baseline(r, "release"), "release")
            with self.assertRaises(ValueError):
                repo_scope.resolve_baseline(r, "does-not-exist")

    def test_detached_head_with_many_branches_requires_explicit_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "trunk")
            git(r, "branch", "feature")
            git(r, "checkout", "-q", "--detach", "HEAD")
            with self.assertRaises(ValueError):
                repo_scope.resolve_baseline(r)

    def test_sole_local_branch_is_used(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "trunk")
            self.assertEqual(repo_scope.resolve_baseline(r), "trunk")

    def test_non_git_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                repo_scope.repository_root(Path(td))

    def test_subdirectory_resolves_to_top_level(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            sub = r / "sub"
            sub.mkdir()
            self.assertEqual(repo_scope.repository_root(sub), r.resolve())

    def test_cli_rejects_output_inside_repo_when_given_subdirectory(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            sub = r / "sub"
            sub.mkdir()
            rc = ra_cli.main(["dossier", str(sub), "--out", str(r / "out")])
            self.assertEqual(rc, 2)
            self.assertFalse((r / "out").exists())

    def test_cli_baseline_helper_maps_errors_to_cli_error(self):
        with tempfile.TemporaryDirectory() as td:
            r = make_repo(Path(td) / "r", "master")
            self.assertEqual(ra_cli._baseline(r, None), "master")
            with self.assertRaises(ra_cli.CliError):
                ra_cli._baseline(r, "absent-branch")


class PackagingTests(unittest.TestCase):
    def test_console_assets_resolve_from_source_tree(self):
        assets = judge_console._assets_dir()
        self.assertTrue((assets / "index.html").is_file())

    def test_skill_path_subcommand_points_at_skill(self):
        self.assertIn("skill-path", (ROOT / "tools" / "ra_cli.py").read_text(encoding="utf-8"))
        candidates = [Path(sys.prefix) / "share" / "repository-archaeologist" / "skills" / "repository-archaeologist",
                      ROOT / "skills" / "repository-archaeologist"]
        self.assertTrue(any((c / "SKILL.md").is_file() for c in candidates))


class RedirectWitnessTests(unittest.TestCase):
    def test_redirect_is_not_scored_as_allow_or_deny(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/api/tags":
                    self.send_response(302)
                    self.send_header("Location", "/denied")
                elif self.path == "/v1/models":
                    self.send_response(302)
                    self.send_header("Location", "/allowed")
                elif self.path == "/denied":
                    self.send_response(403)
                else:
                    self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = "http://127.0.0.1:%d" % server.server_address[1]
            result = openshell_egress_witness.run(base)
        finally:
            server.shutdown()
            server.server_close()
        self.assertFalse(result["expected_allow"])
        self.assertFalse(result["expected_deny"])
        self.assertEqual(result["allowed"]["http_status"], 302)
        self.assertEqual(result["denied"]["http_status"], 302)


if __name__ == "__main__":
    unittest.main()
