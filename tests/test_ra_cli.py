import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

import json
from pathlib import Path
import subprocess
import winhide
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ra_cli


class RaCliTests(unittest.TestCase):
    def test_stress_does_not_override_per_case_timeouts_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "corpus"
            work.mkdir()
            (work / "manifest.json").write_text('{"cases": []}', encoding="utf-8")
            done = subprocess.CompletedProcess(["stress_corpus.py"], 0, "", "")
            with mock.patch.object(ra_cli, "_run", return_value=done) as run:
                rc = ra_cli.main(["stress", "--work-dir", str(work),
                                  "--out", str(Path(td) / "out")])
            self.assertEqual(rc, 0)
            args = run.call_args.args[1]
            self.assertNotIn("--timeout", args)
            self.assertNotIn("--restore-timeout", args)

    def test_stress_forwards_explicit_timeouts(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "corpus"
            work.mkdir()
            (work / "manifest.json").write_text('{"cases": []}', encoding="utf-8")
            done = subprocess.CompletedProcess(["stress_corpus.py"], 0, "", "")
            with mock.patch.object(ra_cli, "_run", return_value=done) as run:
                rc = ra_cli.main(["stress", "--work-dir", str(work),
                                  "--out", str(Path(td) / "out"),
                                  "--timeout", "777", "--restore-timeout", "66"])
            self.assertEqual(rc, 0)
            args = run.call_args.args[1]
            self.assertEqual(args[args.index("--timeout") + 1], "777")
            self.assertEqual(args[args.index("--restore-timeout") + 1], "66")

    def test_help_lists_subcommands(self):
        p = winhide.run([sys.executable, str(ROOT / "tools" / "ra_cli.py"), "--help"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0)
        for name in ("analyze", "dossier", "restore", "verify", "portfolio", "report", "stress", "synthesize", "series", "gate"):
            self.assertIn(name, p.stdout)

    def test_output_inside_source_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            rc = ra_cli.main(["analyze", str(repo), "--out", str(repo / "out")])
            self.assertEqual(rc, 2)
            self.assertFalse((repo / "out").exists())

    def test_verify_missing_marker_is_controlled_error(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            rc = ra_cli.main(["verify", str(repo), "--bundle", str(Path(td) / "nope")])
            self.assertEqual(rc, 2)

    def test_portfolio_dispositions(self):
        ok = {"analysis": {"succeeded": True},
              "restoration": {"class": "skipped_below_branch_threshold", "status": "skipped"}}
        self.assertEqual(ra_cli._classify_portfolio(ok), "success")
        ok["restoration"] = {"class": "patch_series_produced", "status": "succeeded"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "needs_review")
        ok["restoration"] = {"class": "sandbox_clone_failed", "status": "failed"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "failed_closed")
        ok["restoration"] = {"class": "restoration_failed", "status": "failed"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "failed_closed")
        ok["restoration"] = {"class": "archive_no_patch_required", "status": "succeeded"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "success")
        ok["restoration"] = {"class": "not_recorded", "status": "not_recorded"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "needs_review")
        ok["restoration"] = {"class": "restoration_artifacts_unverified", "status": "unknown"}
        self.assertEqual(ra_cli._classify_portfolio(ok), "needs_review")
        ok["restoration"] = {}
        self.assertEqual(ra_cli._classify_portfolio(ok), "needs_review")
        self.assertEqual(ra_cli._classify_portfolio({"analysis": {"succeeded": False}}),
                         "failed_closed")

    def test_dossier_disposition(self):
        self.assertEqual(ra_cli._disposition(False, {"restoration_candidate": 1}), "failed_closed")
        self.assertEqual(ra_cli._disposition(True, {"archive_content_equivalent": 1}), "success")
        self.assertEqual(ra_cli._disposition(True, {"restoration_candidate": 1}), "needs_review")

    def test_series_failure_returns_two(self):
        manifest = {
            "schema": "test",
            "series_ok": False,
            "series": {"validated": ["one"]},
            "summary": {"merged": 1, "commit_failed": 1},
            "halted": {"step": 2, "branch": "two", "reason": "commit_failed"},
        }
        with mock.patch.object(ra_cli.patch_series, "load_synthesis",
                               return_value={}), \
                mock.patch.object(ra_cli.patch_series, "build_series",
                                  return_value=manifest):
            rc = ra_cli.main(["series", "--repo", "repo", "--synthesis", "s.json",
                              "--branch", "one", "--out", "out"])
        self.assertEqual(rc, 2)

    def test_merge_branch_halts_with_merge_head_and_returns_two(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                            return subprocess.run(["git", *args], cwd=repo, check=True,
                                                  capture_output=True, text=True)

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            (repo / "base.txt").write_text("base\n", encoding="utf-8")
            git("add", "base.txt")
            git("commit", "-q", "-m", "base")
            baseline = git("rev-parse", "HEAD").stdout.strip()
            git("checkout", "-q", "-b", "side")
            (repo / "side.txt").write_text("side\n", encoding="utf-8")
            git("add", "side.txt")
            git("commit", "-q", "-m", "side")
            git("checkout", "-q", "main")
            (repo / "main.txt").write_text("main\n", encoding="utf-8")
            git("add", "main.txt")
            git("commit", "-q", "-m", "main")
            git("merge", "--no-ff", "-q", "side", "-m", "merge side")
            head = git("rev-parse", "HEAD").stdout.strip()
            synthesis = root / "synthesis.json"
            synthesis.write_text(json.dumps({
                "schema": ra_cli.patch_series.SYNTHESIS_SCHEMA,
                "baseline_branch": "main",
                "baseline_head": baseline,
                "branches": [{"branch": "merged", "head": head,
                              "disposition": "restoration_candidate"}],
            }, indent=2) + "\n", encoding="utf-8")
            out = root / "out"
            rc = ra_cli.main(["series", "--repo", str(repo),
                              "--synthesis", str(synthesis),
                              "--branch", "merged", "--out", str(out)])
            self.assertEqual(rc, 2)
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["halted"]["reason"], "merge_head")
            self.assertEqual(manifest["series"]["validated"], [])
            patch = out / "series.patch"
            if patch.exists():
                self.assertNotIn(b"side.txt", patch.read_bytes())

    def test_report_is_deterministic_from_corpora(self):
        inputs = []
        for label, name in (("local", "local_results.jsonl"),
                            ("github_clone", "github_clone_results.jsonl")):
            path = ROOT / "docs" / "validation" / name
            if not path.is_file():
                self.skipTest("validation corpus missing")
            inputs += ["--corpus", "%s=%s" % (label, path)]
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            rc = ra_cli.main(["report", *inputs, "--out-dir", str(out)])
            self.assertEqual(rc, 0)
            names = ["QUALIFICATION_REPORT.md", "validation/qualification_summary.json",
                     "validation/case_studies.json", "validation/local_records.jsonl",
                     "validation/github_clone_records.jsonl"]
            first = {n: (out / n).read_bytes() for n in names}
            rc = ra_cli.main(["report", *inputs, "--out-dir", str(out)])
            self.assertEqual(rc, 0)
            for n in names:
                self.assertEqual((out / n).read_bytes(), first[n], n)


if __name__ == "__main__":
    unittest.main()
