"""Validate the public portfolio restoration-priority register without network access."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SHA = re.compile(r"^[0-9a-f]{40}$")
REPOSITORIES = {
    "Footloose9/acpx",
    "Footloose9/agent-conformance-lab",
    "Footloose9/pro-se-legal-assistant",
}


def validate(document: dict) -> dict:
    if document.get("schema") != "repository-archaeologist.portfolio-restoration-priority.v1":
        raise ValueError("unexpected schema")
    candidates = document.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 7:
        raise ValueError("exactly seven candidates are required")
    priorities = [row.get("priority") for row in candidates]
    if priorities != list(range(1, 8)):
        raise ValueError("priorities must be ordered 1..7")
    seen = set()
    for row in candidates:
        key = (row.get("repository"), row.get("candidate"))
        if key in seen:
            raise ValueError(f"duplicate candidate: {key}")
        seen.add(key)
        if row.get("repository") not in REPOSITORIES:
            raise ValueError("candidate repository outside the public restoration scope")
        if row.get("historical_disposition") not in {"integrated", "superseded"}:
            raise ValueError("invalid historical disposition")
        if row.get("current_equivalence") != "unverified":
            raise ValueError("historical candidates must remain unverified")
        if row.get("action") not in {
            "verify_successor_behavior_not_replay",
            "verify_current_retention_not_replay",
        }:
            raise ValueError("invalid candidate action")
        if not SHA.fullmatch(row.get("baseline_head", "")):
            raise ValueError("baseline_head must be a full SHA-1")
        status = row.get("candidate_ref_status")
        if status == "available":
            if not SHA.fullmatch(row.get("candidate_head", "")):
                raise ValueError("available ref requires candidate_head")
            if not SHA.fullmatch(row.get("merge_base", "")):
                raise ValueError("available ref requires merge_base")
            comparison = row.get("comparison")
            if not isinstance(comparison, dict) or comparison.get("changed_file_count") is None:
                raise ValueError("available ref requires comparison metadata")
        elif status == "historical-label-only":
            if row.get("candidate_head") is not None or row.get("comparison") is not None:
                raise ValueError("unresolved historical label cannot have live comparison data")
        else:
            raise ValueError("invalid candidate_ref_status")
        patch = row.get("patch_identity")
        if not isinstance(patch, dict) or patch.get("status") not in {"available", "not_applicable", "unavailable"}:
            raise ValueError("invalid patch identity")
        if row.get("historical_disposition") == "integrated":
            if row.get("merge_verified") is not True or not SHA.fullmatch(row.get("merge_sha", "")):
                raise ValueError("integrated candidate requires verified merge identity")
        dependency = row.get("dependency_context")
        if not isinstance(dependency, dict) or "status" not in dependency:
            raise ValueError("dependency context is required")
    current_result = _validate_current_reconciliation(document, candidates)
    return {
        "schema": document["schema"],
        "status": "verified",
        "candidate_count": len(candidates),
        "available_public_refs": sum(
            row["candidate_ref_status"] == "available" for row in candidates
        ),
        "unresolved_historical_labels": sum(
            row["candidate_ref_status"] == "historical-label-only" for row in candidates
        ),
        **current_result,
    }



def _validate_current_reconciliation(document: dict, historical_candidates: list[dict]) -> dict:
    """Validate the current-head addendum as a closed, no-replay partition."""
    reconciliation = document.get("current_reconciliation")
    if not isinstance(reconciliation, dict):
        raise ValueError("current_reconciliation is required")
    if reconciliation.get("scope") != "public-read-only-current-head-reconciliation":
        raise ValueError("unexpected current reconciliation scope")

    current_heads = reconciliation.get("current_heads")
    if not isinstance(current_heads, dict) or not current_heads:
        raise ValueError("current_heads are required")
    expected_repositories = {row.get("repository") for row in historical_candidates}
    if set(current_heads) != expected_repositories:
        raise ValueError("current_heads must cover exactly the historical repositories")
    for repository, head in current_heads.items():
        if not SHA.fullmatch(head or ""):
            raise ValueError(f"current head must be a full SHA-1: {repository}")

    historical = {
        (row.get("repository"), row.get("candidate")): row
        for row in historical_candidates
    }
    current_candidates = reconciliation.get("candidates")
    if not isinstance(current_candidates, list):
        raise ValueError("current reconciliation candidates are required")

    seen = set()
    for row in current_candidates:
        if not isinstance(row, dict):
            raise ValueError("current reconciliation candidate must be an object")
        key = (row.get("repository"), row.get("candidate"))
        if key in seen:
            raise ValueError(f"duplicate current reconciliation candidate: {key}")
        seen.add(key)
        historical_row = historical.get(key)
        if historical_row is None:
            raise ValueError(f"current reconciliation candidate is not historical: {key}")

        repository = row.get("repository")
        if row.get("baseline_head") != current_heads.get(repository):
            raise ValueError(f"candidate baseline does not match current head: {key}")
        if not SHA.fullmatch(row.get("candidate_head") or ""):
            raise ValueError(f"candidate head must be a full SHA-1: {key}")

        comparison = row.get("comparison")
        if not isinstance(comparison, dict):
            raise ValueError(f"current comparison is required: {key}")
        status = comparison.get("status")
        if status not in {"ancestor", "diverged"}:
            raise ValueError(f"invalid current comparison status: {key}")
        for field in ("ahead_by", "behind_by", "total_commits", "changed_file_count"):
            value = comparison.get(field)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"invalid current comparison field {field}: {key}")
        if status == "ancestor" and (
            comparison["ahead_by"] != 0
            or comparison["total_commits"] != 0
            or comparison["changed_file_count"] != 0
        ):
            raise ValueError(f"ancestor comparison must have no unique changes: {key}")

        if row.get("current_action") not in {
            "none_do_not_replay",
            "none_do_not_replay_successor_resolved",
        }:
            raise ValueError(f"current reconciliation action must be no-replay: {key}")
        if row.get("disposition") not in {
            "archive_content_equivalent",
            "successor_resolved_do_not_replay",
        }:
            raise ValueError(f"invalid current reconciliation disposition: {key}")

    unresolved = reconciliation.get("unresolved_historical_candidates")
    if not isinstance(unresolved, list):
        raise ValueError("unresolved historical candidates are required")
    unresolved_keys = set()
    for row in unresolved:
        if not isinstance(row, dict):
            raise ValueError("unresolved historical candidate must be an object")
        key = (row.get("repository"), row.get("candidate"))
        if key in seen or key in unresolved_keys:
            raise ValueError(f"duplicate or overlapping unresolved candidate: {key}")
        unresolved_keys.add(key)
        historical_row = historical.get(key)
        if historical_row is None:
            raise ValueError(f"unresolved candidate is not historical: {key}")
        if historical_row.get("candidate_ref_status") != "historical-label-only":
            raise ValueError(f"unresolved candidate must have no live ref: {key}")
        if row.get("disposition") != "unresolved_identity_no_replay":
            raise ValueError(f"unresolved candidate must remain no-replay: {key}")

    if len(seen) + len(unresolved_keys) != len(historical_candidates):
        raise ValueError("current reconciliation must partition every historical candidate")
    return {
        "current_head_count": len(current_heads),
        "current_candidate_count": len(seen),
        "unresolved_historical_count": len(unresolved_keys),
    }

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("register", type=Path)
    args = parser.parse_args()
    result = validate(json.loads(args.register.read_text(encoding="utf-8")))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
