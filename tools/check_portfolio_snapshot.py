"""Fail closed when a recorded portfolio snapshot is stale.

The comparison is deliberately network-free. A hosted caller supplies the exact
heads it observed from read-only checkouts or another trusted transport.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SHA = re.compile(r"^[0-9a-f]{40}$")
SCHEMA = "repository-archaeologist.portfolio-snapshot-freshness.v1"


def compare(document: dict, observed_heads: dict[str, str]) -> dict:
    reconciliation = document.get("current_reconciliation")
    if not isinstance(reconciliation, dict):
        raise ValueError("current_reconciliation is required")
    if reconciliation.get("scope") != "public-read-only-current-head-reconciliation":
        raise ValueError("unexpected current reconciliation scope")
    expected = reconciliation.get("current_heads")
    if not isinstance(expected, dict) or not expected:
        raise ValueError("current_heads are required")
    if set(observed_heads) != set(expected):
        raise ValueError("observed heads must cover exactly the snapshot repositories")
    for repository, head in observed_heads.items():
        if not SHA.fullmatch(head or ""):
            raise ValueError(f"observed head must be a full SHA-1: {repository}")
    mismatches = [
        {
            "repository": repository,
            "expected": expected[repository],
            "observed": observed_heads[repository],
        }
        for repository in sorted(expected)
        if expected[repository] != observed_heads[repository]
    ]
    return {
        "schema": SCHEMA,
        "status": "fresh" if not mismatches else "stale",
        "snapshot_resolved_on": document.get("resolved_on"),
        "current_reconciliation_resolved_on": reconciliation.get("resolved_on"),
        "expected_heads": {key: expected[key] for key in sorted(expected)},
        "observed_heads": {key: observed_heads[key] for key in sorted(observed_heads)},
        "mismatches": mismatches,
    }


def _parse_heads(values: list[str]) -> dict[str, str]:
    heads = {}
    for value in values:
        if "=" not in value:
            raise ValueError("--head must be REPOSITORY=SHA")
        repository, head = value.split("=", 1)
        if not repository or repository in heads:
            raise ValueError(f"invalid or duplicate repository in --head: {repository!r}")
        heads[repository] = head
    return heads


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--head", action="append", required=True, metavar="REPOSITORY=SHA")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = compare(
        json.loads(args.snapshot.read_text(encoding="utf-8")),
        _parse_heads(args.head),
    )
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if result["status"] == "fresh" else 2


if __name__ == "__main__":
    raise SystemExit(main())
