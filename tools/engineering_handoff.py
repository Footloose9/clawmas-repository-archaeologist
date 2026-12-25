"""Prepare engineering proposals from RaRa reconciliation; no source mutation."""
import hashlib
import json
from temporal_reconciliation import identity, oid

def handoffs(report):
    if report.get("schema") != "repository-archaeologist.temporal-reconciliation.v1":
        raise ValueError("invalid reconciliation")
    proposals = []
    for row in report["candidates"]:
        if row["disposition"] != "still_recoverable":
            continue
        repo, baseline, candidate = identity(row)
        head = oid(row["observed_head"])
        if not row.get("evidence"):
            raise ValueError("missing evidence")
        proposal = {"repository": repo, "historical_baseline": baseline,
                    "candidate_revision": candidate, "target_revision": head,
                    "evidence": row["evidence"],
                    "required_checks": ["rederive_live_evidence", "trial_apply_in_disposable_clone",
                                        "discover_native_contribution_policy", "evaluate_introduction_history",
                                        "run_native_required_checks", "regression_tests", "review_diff"],
                    "authority": "proposal", "source_mutation_authorized": False}
        proposal["work_key"] = hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()
        proposals.append(proposal)
    return {"schema": "rara.engineering-handoffs.v1", "proposals": proposals}

def federated_cycle(packet):
    """Run incumbent reconciliation and engineering routing as one evidence packet."""
    from temporal_reconciliation import reconcile
    report = reconcile(packet["candidates"], packet["observations"], packet["current_heads"])
    proposals = handoffs(report)
    from structural_restoration import challenge
    structural = []
    for item in packet.get("structural_observations", []):
        repo = item["repository"].lower()
        if packet["current_heads"].get(repo) != item["revision"]:
            raise ValueError("structural observation revision mismatch")
        structural.append({"repository": repo, "challenge": challenge(
            item["revision"], item["nodes"], item["observations"], item.get("assumptions", []))})
    result = {"schema": "rara.federated-cycle.v1", "reconciliation": report,
              "engineering": proposals, "structural_challenges": structural,
              "discovery_errors": packet.get("errors", []), "engineering_complete": False}
    result["evidence_digest"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result

if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    print(json.dumps(federated_cycle(json.loads(args.input.read_text())), sort_keys=True, indent=2))
