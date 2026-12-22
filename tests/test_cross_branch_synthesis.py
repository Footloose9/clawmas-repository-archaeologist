import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cross_branch_synthesis as cbs


def change(path, sha, status="new_content"):
    return {
        "path": path,
        "sha256": sha,
        "status": status,
        "baseline_same_content_paths": [],
        "git_object": {"kind": "blob", "mode": "100644", "oid": "0" * 40},
    }


def branch(name, changes, gate="MANUAL_REVIEW_OF_UNMERGED_HISTORY", unique=("c1",)):
    return {
        "branch": name,
        "head": name * 6,
        "classification": "distinct_from_baseline",
        "recovery_review_gate": gate,
        "branch_unique_commit_ids": list(unique),
        "observed_file_changes": changes,
        "exact_content_relocation_candidates": [],
        "missing_from_branch_tree": [],
    }


def census(branches, equivalents=()):
    return {
        "schema": cbs.CENSUS_SCHEMA,
        "repository": "/example/repo",
        "baseline_branch": "main",
        "baseline_head": "a" * 40,
        "branches": branches,
        "cross_branch_content_equivalence": list(equivalents),
    }


class CrossBranchSynthesisTests(unittest.TestCase):
    def test_independent_branches_get_separate_recovery_steps(self):
        result = cbs.synthesize(census([
            branch("one", [change("one.txt", "1" * 64)]),
            branch("many", [change("a.txt", "2" * 64), change("b.txt", "3" * 64)]),
        ]))
        self.assertEqual(result["schema"], cbs.SCHEMA)
        self.assertEqual(result["clusters"], [])
        order = result["recovery_order"]
        self.assertEqual([step["branches"] for step in order], [["one"], ["many"]])
        self.assertFalse(order[0]["requires_human_decision"])
        self.assertTrue(all(not step["requires_human_decision"] for step in order))
        self.assertFalse(result["constraints"]["mutates_repository"])

    def test_census_deletions_reach_branch_record(self):
        entry = branch("drop", [])
        entry["missing_from_branch_tree"] = ["old.txt", "gone.txt"]
        record = cbs._branch_record(entry)
        self.assertEqual(record["deleted_paths"], ["gone.txt", "old.txt"])
        self.assertEqual(record["changed_paths"], ["gone.txt", "old.txt"])
        result = cbs.synthesize(census([entry]))
        self.assertEqual(len(result["recovery_order"]), 1)

    def test_shared_path_with_divergent_content_is_a_human_choice(self):
        result = cbs.synthesize(census([
            branch("a", [change("shared.txt", "a" * 64)]),
            branch("b", [change("shared.txt", "b" * 64)]),
        ]))
        self.assertEqual(len(result["clusters"]), 1)
        cluster = result["clusters"][0]
        self.assertEqual(cluster["branches"], ["a", "b"])
        self.assertEqual(cluster["disposition"], "requires_human_choice")
        self.assertEqual(cluster["recommended_action"],
                         "resolve_conflicting_shared_paths_then_choose")
        item = cluster["shared_paths"][0]
        self.assertEqual(item["path"], "shared.txt")
        self.assertFalse(item["same_content"])
        self.assertFalse(cluster["auto_merge_authorized"])
        self.assertFalse(cluster["auto_delete_authorized"])
        step = result["recovery_order"][0]
        self.assertTrue(step["requires_human_decision"])
        self.assertEqual(step["kind"], "choice_cluster")

    def test_equivalent_bytes_are_grouped_without_claiming_interchangeability(self):
        shared = "e" * 64
        report = census([
            branch("a", [change("shared.txt", shared)]),
            branch("b", [change("shared.txt", shared)]),
            branch("c", [change("other.txt", "f" * 64)]),
        ], equivalents=[{
            "sha256": shared,
            "occurrences": [
                {"branch": "a", "path": "shared.txt", "mode": "100644", "head": "a" * 40},
                {"branch": "b", "path": "shared.txt", "mode": "100644", "head": "b" * 40},
            ],
            "independent_origin_proven": False,
            "interchangeability_proven": False,
        }])
        result = cbs.synthesize(report)
        cluster = result["clusters"][0]
        self.assertEqual(cluster["branches"], ["a", "b"])
        self.assertEqual(cluster["equivalent_content_sha256"], [shared])
        self.assertTrue(cluster["shared_paths"][0]["same_content"])
        self.assertEqual(cluster["recommended_action"],
                         "choose_one_branch_for_shared_paths")
        self.assertFalse(result["equivalence_groups"][0]["interchangeability_proven"])
        row = next(b for b in result["branches"] if b["branch"] == "a")
        self.assertEqual(row["includes_equivalent_content_of"], ["b"])
        c = next(b for b in result["branches"] if b["branch"] == "c")
        self.assertIsNone(c["cluster"])
        self.assertEqual(c["disposition"], "restoration_candidate")

    def test_deletion_blocks_content_equivalent_archive(self):
        entry = branch("drop", [change("copy.txt", "e" * 64,
                                      status="content_already_in_baseline")])
        entry["missing_from_branch_tree"] = ["del.txt"]
        result = cbs.synthesize(census([entry]))
        row = result["branches"][0]
        self.assertFalse(row["disposition"].startswith("archive_"), row)
        self.assertEqual(row["disposition"], "restoration_candidate")

    def test_unrelated_history_is_a_human_choice(self):
        entry = branch("orphan", [change("only.txt", "f" * 64)],
                       gate="MANUAL_REVIEW_OF_UNRELATED_HISTORY")
        result = cbs.synthesize(census([entry]))
        row = result["branches"][0]
        self.assertEqual(row["disposition"], "candidate_for_human_choice")
        self.assertFalse(row["disposition"].startswith("archive_"), row)

    def test_archive_gates_never_become_recovery_candidates(self):
        result = cbs.synthesize(census([
            branch("merged", [change("x.txt", "1" * 64)],
                   gate="NO_RECOVERY_REQUIRED_BY_ANCESTRY"),
            branch("reverted", [change("x.txt", "2" * 64)],
                   gate="REVIEW_HISTORY_ONLY"),
            branch("duplicate", [change("y.txt", "3" * 64,
                                        status="content_already_in_baseline")]),
        ]))
        self.assertEqual(result["recovery_order"], [])
        for row in result["branches"]:
            self.assertTrue(row["disposition"].startswith("archive_"), row)
        self.assertEqual(result["summary"]["restoration_candidates"], 0)
        self.assertEqual(result["summary"]["cluster_count"], 0)

    def test_unknown_schema_fails_closed(self):
        with self.assertRaises(cbs.SynthesisError):
            cbs.synthesize({"schema": "something.else", "branches": []})
        with self.assertRaises(cbs.SynthesisError):
            cbs.synthesize({"schema": cbs.CENSUS_SCHEMA})

    def test_output_is_deterministic_and_grants_no_authority(self):
        report = census([
            branch("z", [change("same.txt", "1" * 64)]),
            branch("a", [change("same.txt", "2" * 64)]),
        ])
        first = json.dumps(cbs.synthesize(report), sort_keys=True)
        second = json.dumps(cbs.synthesize(json.loads(json.dumps(report))),
                            sort_keys=True)
        self.assertEqual(first, second)
        data = json.loads(first)
        self.assertFalse(data["summary"]["auto_merge_authorized"])
        self.assertFalse(data["summary"]["auto_delete_authorized"])
        self.assertFalse(data["constraints"]["network_access"])
        self.assertEqual([b["cluster"] for b in data["branches"]],
                         ["cluster-01", "cluster-01"])

    def test_cli_writes_report_and_directory_is_accepted(self):
        with tempfile.TemporaryDirectory(prefix="ra-synth-") as tmp:
            tmp = Path(tmp)
            bundle = tmp / "bundle"
            bundle.mkdir()
            report = census([
                branch("a", [change("shared.txt", "1" * 64)]),
                branch("b", [change("shared.txt", "2" * 64)]),
            ])
            (bundle / "report.json").write_text(json.dumps(report), encoding="utf-8")
            out = tmp / "synthesis.json"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "ra_cli.py"), "synthesize",
                 str(bundle), "--out", str(out)],
                cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["schema"], cbs.SCHEMA)
            self.assertFalse(summary["mutates_repository"])
            written = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(written, cbs.synthesize(report))

    def test_cli_rejects_invalid_report_with_exit_2(self):
        with tempfile.TemporaryDirectory(prefix="ra-synth-") as tmp:
            bad = Path(tmp) / "report.json"
            bad.write_text("{}", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "ra_cli.py"), "synthesize",
                 str(bad)],
                cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(proc.returncode, 2)
            self.assertIn("expected", proc.stderr)


if __name__ == "__main__":
    unittest.main()
