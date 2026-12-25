"""Admit narrowly scoped public portfolio metadata for hosted inference."""
from temporal_reconciliation import identity, oid

PORTFOLIO = frozenset("footloose9/"+name for name in (
    "clawmas-repository-archaeologist", "agent-conformance-lab", "acpx",
    "hyperfabric-evolution", "pro-se-legal-assistant", "scientia-universalis"))
QUESTION = ("Identify evidence needed to distinguish integration, supersession and "
            "unresolved divergence. Commit identities alone do not establish semantic equivalence.")


def approve(packet):
    if packet.get('task') == 'architectural_reasoning':
        return approve_issue(packet)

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


def approve_issue(packet):
    if set(packet) != {"task", "approved_for_external_inference", "evidence", "question"}:
        raise ValueError("unexpected packet fields")
    if packet["question"] != "Design a source-bound regression plan; distinguish observed facts from unverified claims.":
        raise ValueError("unexpected question")
    if not isinstance(packet["evidence"], list) or len(packet["evidence"]) != 1:
        raise ValueError("expected one public issue")
    row = packet["evidence"][0]
    if set(row) != {"repository", "issue", "public_issue_excerpt"}:
        raise ValueError("unexpected issue fields")
    if row["repository"] not in PORTFOLIO or type(row["issue"]) is not int or row["issue"] <= 0:
        raise ValueError("invalid public issue identity")
    excerpt = row["public_issue_excerpt"]
    if not isinstance(excerpt, str) or not excerpt.strip() or len(excerpt) > 6000:
        raise ValueError("invalid issue excerpt")
    # The trusted queue producer must verify public visibility and source provenance.
    return dict(packet, approved_for_external_inference=True)
