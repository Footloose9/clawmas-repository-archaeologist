"""Validate the source-bound ACPX successor verification record."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def validate(document: dict) -> dict:
    if document.get("schema") != "repository-archaeologist.acpx-successor-verification.v1":
        raise ValueError("unexpected schema")
    subject = document.get("subject", {})
    if subject.get("fork_repository") != "Footloose9/acpx":
        raise ValueError("unexpected fork repository")
    if subject.get("upstream_repository") != "openclaw/acpx":
        raise ValueError("unexpected upstream repository")
    successors = document.get("successor_prs")
    if [row.get("number") for row in successors or []] != [1045, 1124]:
        raise ValueError("successor PR set must be exactly 1045 and 1124")
    equivalence = document.get("source_equivalence", {})
    if equivalence.get("union_changed_file_count") != 19:
        raise ValueError("unexpected successor file union")
    if equivalence.get("exact_fork_upstream_blob_matches") != 18:
        raise ValueError("unexpected exact-match count")
    files = equivalence.get("files")
    if not isinstance(files, list) or len(files) != 19:
        raise ValueError("file evidence must enumerate the 19-file union")
    mismatches = [row for row in files if not row.get("equal")]
    if [row.get("path") for row in mismatches] != ["CHANGELOG.md"]:
        raise ValueError("only CHANGELOG.md may differ")
    if any(row.get("behavioral") and not row.get("equal") for row in files):
        raise ValueError("behavioral source or regression file differs")
    if document.get("dependencies", {}).get("candidate_changed_dependency_manifests") is not False:
        raise ValueError("candidate dependency-manifest status changed")
    if document.get("conclusion", {}).get("status") != "no_replay_required":
        raise ValueError("historical replay must remain unnecessary")
    return {"schema": document["schema"], "status": "verified", "files": len(files)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(json.loads(args.record.read_text(encoding="utf-8")),), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
