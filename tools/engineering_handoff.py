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
