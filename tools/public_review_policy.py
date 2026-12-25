"""Admit narrowly scoped public portfolio metadata for hosted inference."""
from temporal_reconciliation import identity, oid

PORTFOLIO = frozenset("footloose9/"+name for name in (
    "clawmas-repository-archaeologist", "agent-conformance-lab", "acpx",
    "hyperfabric-evolution", "pro-se-legal-assistant", "scientia-universalis"))
QUESTION = ("Identify evidence needed to distinguish integration, supersession and "
            "unresolved divergence. Commit identities alone do not establish semantic equivalence.")


def approve(packet):
    if set(packet) != {"task", "approved_for_external_inference", "evidence", "question"}:
        raise ValueError("unexpected packet fields")
    if packet["task"] != "semantic_comparison" or packet["question"] != QUESTION:
        raise ValueError("unsupported task")
    if not isinstance(packet["evidence"], list) or len(packet["evidence"]) != 1:
        raise ValueError("expected one candidate")
    row = packet["evidence"][0]
    if set(row) != {"repository", "baseline", "candidate", "observed_head", "disposition"}:
        raise ValueError("unexpected evidence fields")
    repo, baseline, candidate = identity(row)
    if repo not in PORTFOLIO:
        raise ValueError("repository outside approved portfolio")
    oid(row["observed_head"])
    if row["disposition"] not in {"unknown", "unresolved_conflict"}:
        raise ValueError("candidate does not warrant review")
    return dict(packet, approved_for_external_inference=True)
