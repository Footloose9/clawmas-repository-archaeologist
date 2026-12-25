"""Read-only reconciliation of historical restoration candidates.

Evidence is supplied by the caller; this module does not authenticate claims
or infer semantic equivalence from commit ancestry.
"""
import argparse
import json
import re
from collections import Counter

SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
RESOLVED = {"already_integrated", "superseded"}
STATES = RESOLVED | {"still_recoverable", "unresolved_conflict"}


def oid(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("expected full Git object identity")
    return value


def identity(row):
    repo = row["repository"]
    if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("expected owner/repository")
    return repo.lower(), oid(row["baseline"]), oid(row["candidate"])


def reconcile(candidates, observations, current_heads):
    """Return deterministic recommendations, never authorization to mutate."""
    indexed = {}
    for observation in observations:
        key = identity(observation)
        head = oid(observation["observed_head"])
        state = observation["disposition"]
        if state not in STATES:
            raise ValueError("unknown observation disposition")
        evidence = observation["evidence"]
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("missing evidence reference")
        indexed.setdefault((key, head), []).append((state, evidence))
    rows = []
    seen = set()
    for candidate in candidates:
        key = identity(candidate)
        if key in seen:
            raise ValueError("duplicate historical candidate")
        seen.add(key)
        head = current_heads.get(key[0])
        if head is not None:
            oid(head)
        matches = sorted(set(indexed.get((key, head), [])))
        states = {state for state, _ in matches}
        state = next(iter(states)) if len(states) == 1 else "unknown"
        rows.append({"repository": key[0], "baseline": key[1],
                     "candidate": key[2], "observed_head": head,
                     "disposition": state,
                     "evidence": [{"disposition": s, "reference": e} for s, e in matches],
                     "reason": "conflicting_observations" if len(states) > 1 else
                               "caller_supplied_observation" if states else "no_current_observation",
                     "historical_evidence": [{"observed_head": h, "disposition": s, "reference": e}
                         for (k, h), entries in sorted(indexed.items()) if k == key and h != head
                         for s, e in sorted(set(entries))],
                     "restoration_review_required": state not in RESOLVED,
                     "mutation_authorized": False})
    rows.sort(key=lambda row: (row["repository"], row["baseline"], row["candidate"]))
    return {"schema": "repository-archaeologist.temporal-reconciliation.v1",
            "evidence_authenticated": False, "recommendation_only": True,
            "summary": dict(sorted(Counter(row["disposition"] for row in rows).items())),
            "candidates": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON containing candidates, observations and current_heads")
    args = parser.parse_args()
    try:
        with open(args.input, encoding="utf-8") as stream:
            data = json.load(stream)
        result = reconcile(data["candidates"], data["observations"], data["current_heads"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
