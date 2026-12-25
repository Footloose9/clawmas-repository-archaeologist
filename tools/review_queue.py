"""Generate minimal review proposals from temporal reconciliation output.

External inference approval is deliberately separate from packet generation.
"""
import argparse
import hashlib
import json
from pathlib import Path
from temporal_reconciliation import identity, oid


def proposals(report):
    if report.get("schema") != "repository-archaeologist.temporal-reconciliation.v1":
        raise ValueError("unexpected reconciliation schema")
    for row in report["candidates"]:
        if row["disposition"] not in {"unknown", "unresolved_conflict"}:
            continue
        repo, baseline, candidate = identity(row)
        head = row.get("observed_head")
        if head is None:
            continue
        oid(head)
        # No arbitrary source text, local paths, credentials or raw patches.
        packet = {"task": "semantic_comparison",
                  "approved_for_external_inference": False,
                  "evidence": [{"repository": repo, "baseline": baseline,
                                "candidate": candidate, "observed_head": head,
                                "disposition": row["disposition"]}],
                  "question": "Identify evidence needed to distinguish integration, supersession and unresolved divergence. Commit identities alone do not establish semantic equivalence."}
        raw = json.dumps(packet, sort_keys=True, ensure_ascii=False).encode()
        yield hashlib.sha256(raw).hexdigest(), packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    for key, packet in proposals(report):
        target = args.out / (key + ".json")
        try:
            with target.open("x", encoding="utf-8") as stream:
                json.dump(packet, stream, indent=2, sort_keys=True)
        except FileExistsError:
            if json.loads(target.read_text(encoding="utf-8")) != packet:
                raise ValueError("existing packet differs from generated proposal")
        print(key)


if __name__ == "__main__":
    main()
