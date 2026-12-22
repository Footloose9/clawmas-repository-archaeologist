"""Tests for tools/qualification_report.py, the generated-evidence report."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools"))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import qualification_report as qr
import run_local_corpus as rlc


class QualificationReportTests(unittest.TestCase):
    def _fixture(self, root):
        results = os.path.join(root, "results.jsonl")
        rows = []
        ok_dir = os.path.join(root, "run_ok")
        os.makedirs(os.path.join(ok_dir, "restore", "patches"))
        os.makedirs(os.path.join(ok_dir, "out"))
        with open(os.path.join(ok_dir, "restore", "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump({"schema": "test"}, fh)
        for name in ("a.patch", "b.patch"):
            with open(os.path.join(ok_dir, "restore", "patches", name), "w", encoding="utf-8") as fh:
                fh.write("diff --git a/x b/x\n")
        with open(os.path.join(ok_dir, "out", "analysis.log"), "w", encoding="utf-8") as fh:
            fh.write("baseline main\n")
        rows.append({
            "path": r"C:\Users\qual_secret\repo-ok", "branches": 3, "baseline": "main",
            "success": True, "error": None, "run_dir": ok_dir, "seconds": 1.2,
            "mutated": False, "restore_ok": True, "restore_error": None,
            "restore_skipped": False, "fingerprint_unverified": False,
            "exhibit_bytes": 1234, "workflow_seconds": 1.1, "restore_seconds": 0.5,
            "sig": "a" * 16, "started": "2026-12-20T00:00:00Z",
        })
        timeout_dir = os.path.join(root, "run_timeout")
        os.makedirs(os.path.join(timeout_dir, "out"))
        with open(os.path.join(timeout_dir, "out", "workflow.json"), "w", encoding="utf-8") as fh:
            json.dump({"timed_out": True}, fh)
        rows.append({
            "path": r"C:\Users\qual_secret\repo-large", "branches": 814, "baseline": "main",
            "success": False, "error": json.dumps({"steps": [{"step": "analysis", "timed_out": True}]}),
            "run_dir": timeout_dir, "seconds": 240.0, "mutated": False,
            "restore_ok": False, "restore_error": "analysis did not complete",
            "restore_skipped": False, "fingerprint_unverified": False,
            "sig": "b" * 16, "started": "2026-12-20T00:00:00Z",
        })
        missing_dir = os.path.join(root, "run_missing")
        os.makedirs(os.path.join(missing_dir, "out"))
        with open(os.path.join(missing_dir, "out", "analysis.log"), "w", encoding="utf-8") as fh:
            fh.write("fatal: git cat-file -p deadbeef: bad object\n")
        rows.append({
            "path": r"C:\Users\qual_secret\repo-broken", "branches": 2, "baseline": "main",
            "success": False, "error": json.dumps({"steps": [{"step": "analysis", "exit_code": 128}]}),
            "run_dir": missing_dir, "seconds": 0.8, "mutated": False,
            "restore_ok": None, "restore_error": None,
            "restore_skipped": False, "fingerprint_unverified": False,
            "sig": "c" * 16, "started": "2026-12-20T00:00:00Z",
        })
        with open(results, "w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
        return results

    def test_refuses_to_overwrite_input_corpus(self):
        with tempfile.TemporaryDirectory() as root:
            results = self._fixture(root)
            validation = os.path.join(root, "validation")
            os.makedirs(validation)
            target = os.path.join(validation, "local_records.jsonl")
            shutil.copyfile(results, target)
            before = hashlib.sha256(open(target, "rb").read()).hexdigest()
            with self.assertRaisesRegex(ValueError, "overwrite input corpus"):
                qr.generate(["local=" + target], root)
            after = hashlib.sha256(open(target, "rb").read()).hexdigest()
            self.assertEqual(before, after)

    def test_generates_redacted_deterministic_report_without_touching_inputs(self):
        with tempfile.TemporaryDirectory() as root:
            results = self._fixture(root)
            before = hashlib.sha256(open(results, "rb").read()).hexdigest()
            out_a = os.path.join(root, "out_a")
            out_b = os.path.join(root, "out_b")
            summary, cases, _ = qr.generate(["local=" + results], out_a)
            self.assertEqual(qr.main(["--corpus", "local=" + results, "--out-dir", out_b]), 0)
            after = hashlib.sha256(open(results, "rb").read()).hexdigest()
            self.assertEqual(before, after)
            totals = summary["totals"]
            self.assertEqual(totals["repositories"], 3)
            self.assertEqual(totals["analyses_succeeded"], 1)
            self.assertEqual(totals["analyses_failed_closed"], 2)
            self.assertEqual(totals["candidate_patches"], 2)
            self.assertEqual(totals["source_mutations"], 0)
            taxonomy = {row["class"]: row["count"] for row in summary["failure_taxonomy"]}
            self.assertEqual(taxonomy.get("analysis_timeout"), 1)
            self.assertEqual(taxonomy.get("missing_git_object"), 1)
            self.assertTrue(all(row["passed"] for row in summary["integrity_checks"]))
            self.assertTrue(os.path.isfile(os.path.join(out_a, "validation", "local_records.jsonl")))
            self.assertFalse(os.path.exists(os.path.join(out_a, "validation", "local_results.jsonl")))
            for dirpath, _dirs, files in os.walk(out_a):
                for name in files:
                    body = open(os.path.join(dirpath, name), encoding="utf-8").read()
                    self.assertNotIn("qual_secret", body)
                    self.assertNotIn(r"C:\Users", body)
            for name in ("QUALIFICATION_REPORT.md", os.path.join("validation", "qualification_summary.json"),
                         os.path.join("validation", "case_studies.json"),
                         os.path.join("validation", "local_records.jsonl")):
                a = open(os.path.join(out_a, name), "rb").read()
                b = open(os.path.join(out_b, name), "rb").read()
                self.assertEqual(a, b, name)

    def test_recorded_classification_survives_publication_without_run_artifacts(self):
        with tempfile.TemporaryDirectory() as root:
            results = os.path.join(root, "results.jsonl")
            rows = [
                {"path": "local-corpus://subject-0001", "branches": 4, "baseline": "main",
                 "success": True, "error": None, "run_dir": "runs/local/subject-0001",
                 "seconds": 2.0, "mutated": False, "restore_ok": True, "restore_error": None,
                 "restore_skipped": False, "fingerprint_unverified": False, "exhibit_bytes": 100,
                 "restoration_manifest_present": True, "restoration_patch_count": 2,
                 "restoration_status": "succeeded", "restoration_class": "patch_series_produced",
                 "sig": "d" * 16, "started": "2026-12-20T00:00:00Z"},
                {"path": "local-corpus://subject-0002", "branches": 814, "baseline": "main",
                 "success": False, "error": "withheld: detailed log is not published",
                 "run_dir": "runs/local/subject-0002", "seconds": 240.0, "mutated": False,
                 "restore_ok": False, "restore_error": None, "restore_skipped": False,
                 "fingerprint_unverified": False, "failure_class": "analysis_timeout",
                 "restoration_manifest_present": False, "restoration_patch_count": None,
                 "restoration_status": "not_attempted", "restoration_class": "not_attempted",
                 "sig": "e" * 16, "started": "2026-12-20T00:00:00Z"},
                {"path": "local-corpus://subject-0003", "branches": 5, "baseline": "main",
                 "success": True, "error": None, "run_dir": "runs/local/subject-0003",
                 "seconds": 3.0, "mutated": False, "restore_ok": False,
                 "restore_error": "withheld: detailed log is not published",
                 "restore_skipped": False, "fingerprint_unverified": False, "exhibit_bytes": 90,
                 "restoration_manifest_present": False, "restoration_patch_count": None,
                 "restoration_status": "failed", "restoration_class": "sandbox_clone_failed",
                 "sig": "f" * 16, "started": "2026-12-20T00:00:00Z"},
            ]
            with open(results, "w", encoding="utf-8", newline="\n") as fh:
                for row in rows:
                    fh.write(json.dumps(row, sort_keys=True) + "\n")
            out = os.path.join(root, "out")
            summary, _cases, _ = qr.generate(["local=" + results], out)
            self.assertEqual(summary["totals"]["candidate_patches"], 2)
            self.assertEqual(summary["totals"]["restoration_patch_series"], 1)
            self.assertEqual(summary["totals"]["restoration_failed_closed"], 1)
            taxonomy = {row["class"]: row["count"] for row in summary["failure_taxonomy"]}
            self.assertEqual(taxonomy.get("analysis_timeout"), 1)
            body = open(os.path.join(out, "validation", "local_records.jsonl"), encoding="utf-8").read()
            self.assertNotIn("C:\\Users", body)
            self.assertNotIn("withheld", body)

    def test_manifest_with_zero_patches_and_unknown_count_are_honest(self):
        with tempfile.TemporaryDirectory() as root:
            results = os.path.join(root, "results.jsonl")
            rows = []
            for index, count in enumerate((0, None), start=1):
                rows.append({
                    "path": "local-corpus://subject-000%d" % index, "branches": 4,
                    "baseline": "main", "success": True, "error": None,
                    "run_dir": "runs/local/subject-000%d" % index, "seconds": 1.0,
                    "mutated": False, "restore_ok": True, "restore_error": None,
                    "restore_skipped": False, "fingerprint_unverified": False,
                    "exhibit_bytes": 10, "restoration_manifest_present": True,
                    "restoration_patch_count": count, "sig": "c" * 16,
                    "started": "2026-12-20T00:00:00Z"})
            with open(results, "w", encoding="utf-8", newline="\n") as fh:
                for row in rows:
                    fh.write(json.dumps(row, sort_keys=True) + "\n")
            out = os.path.join(root, "out")
            summary, _cases, _ = qr.generate(["local=" + results], out)
            records = [json.loads(line) for line in open(
                os.path.join(out, "validation", "local_records.jsonl"),
                encoding="utf-8") if line.strip()]
            classes = sorted(record["restoration"]["class"] for record in records)
            self.assertEqual(classes, ["archive_no_patch_required",
                                       "restoration_artifacts_unverified"])
            self.assertEqual(len({record["id"] for record in records}), 2)
            taxonomy = {row["class"]: row["count"]
                        for row in summary["restoration_taxonomy"]}
            self.assertEqual(taxonomy.get("archive_no_patch_required"), 1)
            self.assertEqual(taxonomy.get("restoration_artifacts_unverified"), 1)

    def test_invalid_input_returns_exit_code_two(self):
        with tempfile.TemporaryDirectory() as root:
            code = qr.main(["--corpus", "local=" + os.path.join(root, "absent.jsonl"),
                            "--out-dir", os.path.join(root, "out")])
            self.assertEqual(code, 2)


class RestorationManifestTests(unittest.TestCase):
    """Restoration manifests must not masquerade as "no patches required"."""

    def _restore(self, root, manifest, patch_names):
        restore = os.path.join(root, "restore")
        os.makedirs(os.path.join(restore, "patches"))
        if manifest is not None:
            if isinstance(manifest, (dict, list)):
                manifest = json.dumps(manifest)
            mode = "wb" if isinstance(manifest, bytes) else "w"
            kwargs = {} if isinstance(manifest, bytes) else {"encoding": "utf-8"}
            with open(os.path.join(restore, "manifest.json"), mode, **kwargs) as fh:
                fh.write(manifest)
        for name in patch_names:
            with open(os.path.join(restore, "patches", name), "w", encoding="utf-8") as fh:
                fh.write("diff --git a/x b/x\n")
        return restore

    def _raw(self, root):
        return {
            "path": "local-corpus://subject-0001", "branches": 3, "baseline": "main",
            "success": True, "error": None, "run_dir": root, "seconds": 1.0,
            "mutated": False, "restore_ok": True, "restore_error": None,
            "restore_skipped": False, "fingerprint_unverified": False,
            "exhibit_bytes": 10, "sig": "c" * 16,
            "started": "2026-12-20T00:00:00Z",
        }

    def test_unreadable_manifest_is_unverified(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, "{not json", [])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertTrue(rec["restoration"]["manifest_present"])
            self.assertIsNone(rec["restoration"]["patch_count"])
            self.assertEqual(rec["restoration"]["class"], "restoration_artifacts_unverified")
            present, count, error, manifest = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertIsNone(count)
            self.assertIsNotNone(error)
            self.assertIsNone(manifest)

    def test_manifest_patch_list_mismatch_is_unverified(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, {"patches": ["a.patch", "b.patch"]}, ["a.patch"])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertIsNone(rec["restoration"]["patch_count"])
            self.assertEqual(rec["restoration"]["class"], "restoration_artifacts_unverified")
            present, count, error, manifest = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertIsNone(count)
            self.assertIn("does not match", error)
            self.assertEqual(manifest["patches"], ["a.patch", "b.patch"])

    def test_non_object_manifest_is_unverified(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, "[]", [])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertTrue(rec["restoration"]["manifest_present"])
            self.assertIsNone(rec["restoration"]["patch_count"])
            self.assertEqual(rec["restoration"]["class"], "restoration_artifacts_unverified")

    def test_non_list_patch_list_is_unverified(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, {"patches": "a.patch,b.patch"}, [])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertTrue(rec["restoration"]["manifest_present"])
            self.assertIsNone(rec["restoration"]["patch_count"])
            self.assertEqual(rec["restoration"]["class"], "restoration_artifacts_unverified")
            present, count, error, manifest = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertIsNone(count)
            self.assertIn("not an array of strings", error)

    def test_zero_patch_manifest_is_archive_no_patch_required(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, {"patches": []}, [])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertEqual(rec["restoration"]["patch_count"], 0)
            self.assertEqual(rec["restoration"]["class"], "archive_no_patch_required")
            present, count, error, _ = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertEqual(count, 0)
            self.assertIsNone(error)

    def test_positive_patch_manifest_is_patch_series_produced(self):
        with tempfile.TemporaryDirectory() as root:
            restore = self._restore(root, {"patches": ["a.patch", "b.patch"]},
                                    ["a.patch", "b.patch"])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertEqual(rec["restoration"]["patch_count"], 2)
            self.assertEqual(rec["restoration"]["class"], "patch_series_produced")
            present, count, error, _ = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertEqual(count, 2)
            self.assertIsNone(error)

    def test_patch_refs_derived_from_entries_and_integration(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = {
                "entries": [
                    {"branch": "a", "patch": "patches/a.patch"},
                    {"branch": "b", "patch": "patches/b.patch"},
                    {"branch": "c"},
                ],
                "integration": {"patch": "patches/integration.patch"},
            }
            restore = self._restore(root, manifest, ["a.patch", "b.patch", "integration.patch"])
            rec = qr.normalize_record("local", self._raw(root))
            self.assertEqual(rec["restoration"]["patch_count"], 3)
            self.assertEqual(rec["restoration"]["class"], "patch_series_produced")
            present, count, error, _ = rlc._restoration_manifest_stats(restore)
            self.assertTrue(present)
            self.assertEqual(count, 3)
            self.assertIsNone(error)


if __name__ == "__main__":
    unittest.main()
