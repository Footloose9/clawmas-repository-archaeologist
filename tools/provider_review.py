"""Provider-neutral review entry point; configuration is operator-owned."""
import hashlib
import json
from inference_providers import invoke
from inference_transports import TRANSPORTS
from public_review_policy import approve

def review(packet, config, approved_bindings, environ=None):
    packet = approve(packet)
    binding = (config["name"], config["endpoint"], config["credential_env"], config["transport"])
    if binding not in approved_bindings:
        raise ValueError("provider endpoint and credential binding not approved")
    raw = json.dumps(packet, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    result = invoke(config, TRANSPORTS, packet, environ)
    response = result["result"]
    return {"schema":"repository-archaeologist.semantic-review.v1",
            "packet_sha256":digest, "provider":result["provider"],
            "transport":result["transport"], "requested_model":result["requested_model"],
            "reported_model":response["reported_model"], "response_id":response["response_id"],
            "status":"completed", "usage":response["usage"],
            "output":[{"type":"message","content":[{"type":"output_text","text":response["text"]}]}],
            "recommendation_only":True, "evidence_authenticated":False}
