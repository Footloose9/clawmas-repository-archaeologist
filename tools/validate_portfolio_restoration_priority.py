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
