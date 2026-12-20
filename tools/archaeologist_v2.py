#!/usr/bin/env python3
"""Evidence-only Git archaeology: preserve v1 census and add ancestry and relocation gates."""
import argparse
import json
from pathlib import Path
from report_output import write_report

from archaeologist import analyze as analyze_v1
from archaeologist import git


def analyze(repo, baseline="main"):
    repo = Path(repo).resolve()
    report = analyze_v1(repo, baseline)
    report["schema"] = "clawmas.archaeologist.census.v2"
    report["interpretation_rules"] = {
        "tree_difference_is_not_unmerged_history": True,
        "same_blob_does_not_prove_rename_intent": True,
        "non_ancestor_branches_require_review_not_automatic_merge": True,
        # Sovereign Human Principle: each rule has demonstrable causal justification.
        # Tree difference alone does not imply unmerged history — shared ancestry
        # may produce divergent tips without unmerged intermediate commits.
        # Same blob at different paths does not prove rename intent — content
        # equivalence may arise from common ancestry or independent evolution.
        # Non-ancestor branches always require manual review; automatic merge
        # would lose lineage integrity and risk unintended data loss.
    }
    base_head = report["baseline_head"]
    for branch in report["branches"]:
        tip = branch["head"]
        common = branch["merge_base"]
        unmerged = branch["branch_unique_commit_ids"]
        if not report["ancestry_complete"]:
            lineage = "incomplete_history"
        elif tip == base_head:
            lineage = "same_head"
        elif common == tip:
            lineage = "tip_ancestor_of_baseline"
        elif common == base_head:
            lineage = "baseline_ancestor_of_tip"
        elif not branch["merge_bases"]:
            lineage = "no_common_ancestor_observed"
        elif branch.get("partial_divergence", False):
            lineage = "partial_divergence"
        else:
            lineage = "diverged_from_baseline"
        branch["lineage"] = {
            "classification": lineage,
            "tip_commits_not_reachable_from_baseline": unmerged,
            "tip_commit_not_reachable_count": len(unmerged),
            "ancestry_assessed_at_baseline_head": base_head,
        }
        missing = set(branch["missing_from_branch_tree"])
        relocations = []
        for observed in branch["observed_file_changes"]:
            # Collect relocation candidates where content already existed in
            # the baseline but has been moved to a new path on this branch.
            # Sovereign Human Principle: only content with verified baseline
            # provenance is auto-flagged; content outside the baseline requires
            # manual review of relocation intent.
            if observed["status"] == "content_already_in_baseline":
                if observed["path"] in missing:
                    continue
                for prior in sorted(set(observed["baseline_same_content_paths"]) & missing):
                    relocations.append({
                        "from_path": prior,
                        "to_path": observed["path"],
                        "sha256": observed["sha256"],
                        "evidence": "exact_content_relocation_candidate",
                        "rename_intent_proven": False,
                    })
            # Outside-baseline relocation candidates: content moved between
            # branches that was never in the fixed baseline. These require
            # manual review rather than automatic classification.
            elif observed["status"] == "outside_baseline_relocation":
                if observed["path"] in missing:
                    continue
                relocations.append({
                    "from_path": observed.get("original_baseline_path", "unknown"),
                    "to_path": observed["path"],
                    "sha256": observed["sha256"],
                    "evidence": "outside_baseline_relocation_candidate",
                    "rename_intent_proven": None,
                })
        branch["exact_content_relocation_candidates"] = sorted(
            relocations, key=lambda x: (x["from_path"], x["to_path"])
        )
        # Sovereign Human Principle: recovery gate depends on both lineage
        # classification and the branch's pre-existing classification from v1.
        # Each action has a causal justification tied to preserving lineage integrity.
        if lineage == "incomplete_history":
            action = "MANUAL_REVIEW_INCOMPLETE_HISTORY"
        elif lineage in ("same_head", "tip_ancestor_of_baseline"):
            action = "NO_RECOVERY_REQUIRED_BY_ANCESTRY"
        elif lineage == "no_common_ancestor_observed":
            action = "MANUAL_REVIEW_OF_UNRELATED_HISTORY"
        elif branch["classification"] == "same_tree_as_baseline":
            action = "REVIEW_HISTORY_ONLY"
        else:
            action = "MANUAL_REVIEW_OF_UNMERGED_HISTORY"
        branch["recovery_review_gate"] = action
        branch["auto_merge_authorized"] = False
        branch["auto_delete_authorized"] = False
    by_digest = {}
    for branch in report["branches"]:
        for change in branch["observed_file_changes"]:
            digest = change["sha256"]
            if digest is not None:
                by_digest.setdefault(digest, []).append({
                    "branch": branch["branch"], "path": change["path"],
                    "mode": change["git_object"]["mode"], "head": branch["head"],
                })
    report["cross_branch_content_equivalence"] = [
        {"sha256": digest, "occurrences": occurrences,
         "independent_origin_proven": False, "interchangeability_proven": False}
        for digest, occurrences in sorted(by_digest.items())
        if len({item["branch"] for item in occurrences}) > 1
    ]
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True)
    p.add_argument("--baseline", default="main")
    p.add_argument("--out")
    args = p.parse_args()
    result = analyze(args.repo, args.baseline)
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        write_report(args.repo, args.out, output)
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
