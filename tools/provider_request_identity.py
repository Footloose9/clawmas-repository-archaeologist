"""Separate evidence identity from provider execution identity."""
import hashlib
import json

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

def identities(packet, config):
    evidence = digest(packet)
    execution = digest({"packet_sha256":evidence, "provider":config["name"],
                        "endpoint":config["endpoint"], "transport":config["transport"],
                        "model":config["model"], "contract":"provider-review-v2"})
    return {"packet_sha256":evidence, "review_key":execution}

def reusable(packet, receipts):
    evidence = digest(packet)
    return sorted({r["review_key"] for r in receipts
                   if r.get("packet_sha256") == evidence
                   and r.get("status") == "completed"
                   and isinstance(r.get("review_key"), str)})
