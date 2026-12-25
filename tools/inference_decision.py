"""Decide whether an explicitly approved evidence packet warrants inference."""
import hashlib
import json

REASONING_TASKS = {"semantic_comparison", "architectural_reasoning", "research_synthesis"}


def decide(packet, model, completed_keys=()):
    if not isinstance(packet, dict):
        raise ValueError("packet must be an object")
    raw = json.dumps(packet, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    key = hashlib.sha256(json.dumps([digest, model, "semantic-review-v1"]).encode()).hexdigest()
    if packet.get("task") not in REASONING_TASKS:
        reason = "deterministic_or_unknown_task"
    elif packet.get("approved_for_external_inference") is not True:
        reason = "external_inference_not_approved"
    elif not isinstance(packet.get("evidence"), list) or not packet["evidence"]:
        reason = "missing_evidence"
    elif key in completed_keys:
        reason = "already_reviewed"
    else:
        reason = "reasoning_required"
    return {"invoke": reason == "reasoning_required", "reason": reason,
            "packet_sha256": digest, "review_key": key}
