import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ci_gate


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class CiGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.dossier = self.root / "dossier"
        (self.dossier / "analysis" / "evidence").mkdir(parents=True)
        artifact = self.dossier / "exhibit.html"
        artifact.write_text("<html>evidence</html>\n", encoding="utf-8")
        manifest = {
            "schema": ci_gate.DOSSIER_SCHEMA,
            "repository": {"root": str(self.repo), "baseline": "main"},
            "analysis": {"success": True,
                          "exhibit_sha256": sha(artifact),
                          "exhibit_bytes": artifact.stat().st_size},
            "restoration": {"auto_merge": False, "auto_delete": False},
            "invariants": {"source_repository_mutated": False,
                           "recommendation_only": True,
                           "fingerprint_before": "abc", "fingerprint_after": "abc"},
            "files": {"exhibit.html": {"sha256": sha(artifact),
                                       "bytes": artifact.stat().st_size}},
        }
        self.manifest = manifest
        self._write_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def _write_manifest(self):
        (self.dossier / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def _patch_rerender(self):
        return mock.patch.object(
            ci_gate, "_rerender_exhibit",
            return_value=((self.dossier / "exhibit.html").read_bytes(), ""))

    def test_valid_dossier_passes_when_evidence_rederives(self):
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")) as rederive, \
                self._patch_rerender():
            result = ci_gate.evaluate(self.dossier)
        self.assertTrue(result["passed"])
        self.assertTrue(result["checks"]["rederivation"])
        self.assertEqual(result["problems"], [])
        self.assertFalse(result["mutates_repository"])
        bundle = self.dossier / "analysis" / "evidence"
        rederive.assert_called_once_with(self.repo.resolve(), bundle, "main", 900.0)

    def test_failed_rederivation_fails_closed_without_claiming_manifest_drift(self):
        with mock.patch.object(ci_gate, "_rederive", return_value=(False, "drift")):
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertTrue(result["checks"]["manifest"])
        self.assertFalse(result["checks"]["rederivation"])
        self.assertIn("no longer re-derives", " ".join(result["problems"]))

    def test_tampered_artifact_fails_closed_before_rederivation(self):
        (self.dossier / "exhibit.html").write_text("changed\n", encoding="utf-8")
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["manifest"])
        self.assertIn("sha256 mismatch: exhibit.html", result["problems"])
        rederive.assert_not_called()

    def test_extra_file_not_in_manifest_fails_closed(self):
        (self.dossier / "smuggled.txt").write_text("x\n", encoding="utf-8")
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")):
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertIn("unexpected file not in manifest: smuggled.txt", result["problems"])

    def test_dict_fingerprints_pass(self):
        self.manifest["invariants"]["fingerprint_before"] = {
            "head": "a" * 40, "symbolic_head": "refs/heads/main", "refs": ""}
        self.manifest["invariants"]["fingerprint_after"] = dict(
            self.manifest["invariants"]["fingerprint_before"])
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")) as rederive, \
                self._patch_rerender():
            result = ci_gate.evaluate(self.dossier)
        self.assertTrue(result["passed"])
        self.assertEqual(result["problems"], [])
        rederive.assert_called_once()

    def test_structured_fingerprints_pass_when_unchanged(self):
        fingerprint = {
            "head": "abc123",
            "refs": "abc123 refs/heads/main",
            "symbolic_head": "refs/heads/main",
        }
        self.manifest["invariants"]["fingerprint_before"] = fingerprint
        self.manifest["invariants"]["fingerprint_after"] = dict(fingerprint)
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")), \
                self._patch_rerender():
            result = ci_gate.evaluate(self.dossier)
        self.assertTrue(result["passed"])
        self.assertEqual(result["problems"], [])

    def test_changed_structured_fingerprint_fails_closed(self):
        before = {
            "head": "abc123",
            "refs": "abc123 refs/heads/main",
            "symbolic_head": "refs/heads/main",
        }
        after = dict(before)
        after["head"] = "def456"
        self.manifest["invariants"]["fingerprint_before"] = before
        self.manifest["invariants"]["fingerprint_after"] = after
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertIn("source fingerprint changed between before and after",
                      " ".join(result["problems"]))
        rederive.assert_not_called()

    def test_malformed_structured_fingerprint_fails_closed(self):
        self.manifest["invariants"]["fingerprint_before"] = {}
        self.manifest["invariants"]["fingerprint_after"] = {}
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertIn("source fingerprint evidence is missing",
                      " ".join(result["problems"]))
        rederive.assert_not_called()

    def test_manifest_files_update_does_not_override_stale_analysis_digest(self):
        artifact = self.dossier / "exhibit.html"
        artifact.write_text("tampered\n", encoding="utf-8")
        self.manifest["files"]["exhibit.html"] = {
            "sha256": sha(artifact), "bytes": artifact.stat().st_size}
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["invariants"])
        self.assertIn("analysis exhibit digest does not match exhibit.html",
                      result["problems"])
        rederive.assert_not_called()

    def test_false_invariants_fail_closed(self):
        self.manifest["restoration"]["auto_merge"] = True
        self.manifest["invariants"]["fingerprint_after"] = "def"
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["invariants"])
        joined = " ".join(result["problems"])
        self.assertIn("automatic merge or delete", joined)
        self.assertIn("fingerprint changed", joined)
        rederive.assert_not_called()

    def test_repo_and_baseline_override_reach_rederivation(self):
        other = self.root / "other"
        other.mkdir()
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")) as rederive, \
                self._patch_rerender():
            result = ci_gate.evaluate(self.dossier, repo=other, baseline="trunk")
        self.assertTrue(result["passed"])
        self.assertEqual(result["repository"], str(other.resolve()))
        self.assertEqual(result["baseline"], "trunk")
        rederive.assert_called_once_with(other.resolve(),
                                         self.dossier / "analysis" / "evidence",
                                         "trunk", 900.0)

    def test_missing_repository_fails_closed(self):
        self.repo.rmdir()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertIn("repository not found", " ".join(result["problems"]))
        rederive.assert_not_called()

    def test_manifest_path_escaping_the_dossier_fails_closed(self):
        outside = self.root / "secret.txt"
        outside.write_text("outside\n", encoding="utf-8")
        self.manifest["files"]["../secret.txt"] = {"sha256": sha(outside),
                                                   "bytes": outside.stat().st_size}
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["manifest"])
        self.assertIn("unsafe manifest path", " ".join(result["problems"]))
        rederive.assert_not_called()

    def test_malformed_invariants_object_fails_closed(self):
        self.manifest["invariants"] = ["source_repository_mutated", False]
        self.manifest["restoration"] = "disabled"
        self.manifest["analysis"] = None
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["invariants"])
        joined = " ".join(result["problems"])
        self.assertIn("invariants is not an object", joined)
        self.assertIn("restoration is not an object", joined)
        self.assertIn("analysis was not successful", joined)
        rederive.assert_not_called()

    def test_unrecorded_repository_does_not_fall_back_to_cwd(self):
        del self.manifest["repository"]
        self._write_manifest()
        with mock.patch.object(ci_gate, "_rederive") as rederive:
            result = ci_gate.evaluate(self.dossier)
        self.assertFalse(result["passed"])
        self.assertIn("repository is not recorded", " ".join(result["problems"]))
        rederive.assert_not_called()

    def test_cli_exit_zero_on_pass_and_two_on_fail(self):
        with mock.patch.object(ci_gate, "_rederive", return_value=(True, "ok")), \
                self._patch_rerender():
            self.assertEqual(ci_gate.main(["--dossier", str(self.dossier)]), 0)
        (self.dossier / "exhibit.html").write_text("tampered\n", encoding="utf-8")
        with mock.patch.object(ci_gate, "_rederive") as rederive, \
                self._patch_rerender():
            self.assertEqual(ci_gate.main(["--dossier", str(self.dossier)]), 2)
        rederive.assert_not_called()

    def test_missing_manifest_returns_two(self):
        (self.dossier / "manifest.json").unlink()
        self.assertEqual(ci_gate.main(["--dossier", str(self.dossier)]), 2)


class GateAnalysisDigestTests(unittest.TestCase):
    def test_manifest_only_tamper_is_caught_by_analysis_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(["git", *args], cwd=repo, check=True,
                               capture_output=True, text=True)

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            (repo / "README.md").write_text("hello\n", encoding="utf-8")
            git("add", "README.md")
            git("commit", "-q", "-m", "base")

            dossier = root / "dossier"
            built = subprocess.run(
                [sys.executable, str(ROOT / "tools/ra_cli.py"), "dossier",
                 str(repo), "--out", str(dossier)],
                capture_output=True, text=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr)

            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ci_gate.main(["--dossier", str(dossier)]), 0)

            exhibit = dossier / "exhibit.html"
            exhibit.write_bytes(exhibit.read_bytes() + b"tamper\n")
            manifest_path = dossier / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            meta = manifest["files"]["exhibit.html"]
            meta["sha256"] = sha(exhibit)
            meta["bytes"] = exhibit.stat().st_size
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )

            with contextlib.redirect_stdout(io.StringIO()) as output:
                rc = ci_gate.main(["--dossier", str(dossier)])
            self.assertEqual(rc, 2)
            result = json.loads(output.getvalue())
            self.assertFalse(result["passed"])
            self.assertIn("analysis exhibit digest", " ".join(result["problems"]))

    def test_full_manifest_and_analysis_rewrite_is_caught_by_rerender(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                subprocess.run(["git", *args], cwd=repo, check=True,
                               capture_output=True, text=True)

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            (repo / "README.md").write_text("hello\n", encoding="utf-8")
            git("add", "README.md")
            git("commit", "-q", "-m", "base")

            dossier = root / "dossier"
            built = subprocess.run(
                [sys.executable, str(ROOT / "tools/ra_cli.py"), "dossier",
                 str(repo), "--out", str(dossier)],
                capture_output=True, text=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr)

            exhibit = dossier / "exhibit.html"
            exhibit.write_bytes(exhibit.read_bytes() + b"forged\n")
            manifest_path = dossier / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            meta = manifest["files"]["exhibit.html"]
            meta["sha256"] = sha(exhibit)
            meta["bytes"] = exhibit.stat().st_size
            manifest["analysis"]["exhibit_sha256"] = sha(exhibit)
            manifest["analysis"]["exhibit_bytes"] = exhibit.stat().st_size
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )

            with contextlib.redirect_stdout(io.StringIO()) as output:
                rc = ci_gate.main(["--dossier", str(dossier)])
            self.assertEqual(rc, 2)
            result = json.loads(output.getvalue())
            self.assertFalse(result["passed"])
            self.assertIn("does not match re-rendered evidence exhibit",
                          " ".join(result["problems"]))


if __name__ == "__main__":
    unittest.main()
