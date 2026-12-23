# NVIDIA OpenShell read-only network boundary witness

## Purpose
Demonstrate that an approved model-metadata path is accessible inside an OpenShell sandbox while a different metadata endpoint on the same authorized Ollama service is not. No inference is requested, no credentials are supplied, and no filesystem changes are attempted.

## Reproduction

From the intended, authorized OpenShell sandbox only:

```text
python3.14 tools/openshell_egress_witness.py --base http://<authorized-local-endpoint>:11434
```

The witness performs only HTTP GET to /v1/models and /api/tags on the explicitly configured authorized local Ollama endpoint. The two response bodies are discarded. The process exits 0 only for allowed HTTP 200 and disallowed HTTP 403; any other result exits 2. It uses Python standard library and disables inherited HTTP proxies for this local check.

## Observed R207 reference result

A native OpenShell sandbox returned:

```json
{
  "allowed": {"path": "/v1/models", "http_status": 200, "body_discarded": true},
  "denied": {"path": "/api/tags", "http_status": 403, "body_discarded": true},
  "expected_allow": true,
  "expected_deny": true
}
```

An independent host-local read-only GET of the same `/api/tags` endpoint returned 200. Thus the API endpoint was healthy on the host while it was rejected on the restricted sandbox route. A private read-only supervisor-log probe separately recorded the matching allowed `/v1/models` and denied `/api/tags` requests, including the L7 reason that `/api/tags` was not permitted by policy under `clawmas-r166-host-egress`. This establishes native policy attribution for the metadata witness. It is not a receipt-level attestation of the R209 archaeology run and does not prove a filesystem boundary.

## Qualifications and boundaries

- HTTP 403 alone is not a cryptographic attestation of policy origin. Preserve policy identity and supervisor logs before claiming authoritative policy enforcement.
- The earlier R207 witness was a separate native call; R213 subsequently established same-workflow OpenClaw correlation.
- It proves no filesystem boundary or credential isolation by itself. Do not extrapolate it beyond local model-metadata egress.
- Local agent success, independently verified archaeology evidence, and a genuine denied operation from the final recorded workflow are separate submission gates. The current native denial log belongs to the metadata witness; R213 subsequently established same-workflow correlation.
- Windows offline unit tests: 2/2 pass using fake HTTP openers and no network access; the positive and negative exit condition are distinguished.

## Subsequent same-workflow qualification

The recorded R213 OpenClaw workflow executed the native OpenShell runner, metadata witness and independent verifier, each with exit code zero. Native L7 policy logs correlated the allowed GET /v1/models (200) and denied GET /api/tags (403) with the execution window. The examined source remained clean. This demonstrates path-scoped network enforcement, not universal isolation or cryptographic execution attestation. The evidence receipt retains native_execution_verified=false and authority_attested=false. Video and submission were pending at R213; both are now published (see `R240_SUBMISSION_RECONCILIATION.md`).
