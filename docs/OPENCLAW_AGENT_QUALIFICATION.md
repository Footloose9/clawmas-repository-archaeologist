# R209: cloud OpenClaw control and evidence qualification

## Earlier accepted qualification (R209)

R209 completed a cloud-backed OpenClaw turn using `openai/gpt-5.6-luna` to control an existing native NVIDIA OpenShell sandbox. The cloud model remained outside the sandbox; no credentials or model configuration were copied into it, and the existing sandbox policy was not changed.

The agent used OpenClaw `exec` to invoke the source-bound, read-only archaeology runner, then used OpenClaw `read` to inspect the delivered report and returned a final response. The fresh evidence identity was `R209_AGENT_EVIDENCE`; no existing bundle or marker was overwritten.

- Runner exit: **0**.
- Independent in-sandbox verifier exit: **0**.
- Classifications: `dual-budget`, `phase-observability`, and `timeout-budget`; all `distinct_from_baseline`; manual review required; no automatic merge/delete authorization.
- Report SHA-256: `da35788cf1d7990f49ed76920ce3e0a614bdac2063e74625c96c1b741d798e36`.
- Receipt SHA-256: `455a93db99d6e974fa3df0772a7b6e28835a6374d24731020ac1664b47407388`.
- Commit/marker SHA-256: `3d3e2e508920e8546696bb21ba64ed94a3cec88402f51e5666e4052bec6fd9aa`.
- Marker and `commit.json` are byte-identical; report, receipt, and commit digests agree; `pre_execution_context_matched=true`.
- Recorded full regression: **67 passed, 3 Linux-only skips**.

This is a new R209 execution even though its deterministic report digest equals an earlier checkpoint. The fresh bundle, cloud OpenClaw tool trace, verifier result, and delivered response establish the new execution; the matching digest alone does not.

## Attribution boundary

The archaeology receipt explicitly records:

- `native_execution: null`
- `native_execution_verified: false`
- `authority_attested: false`

Therefore this qualification supports a cloud-controlled OpenClaw workflow through an existing OpenShell boundary, but it does not claim that the archaeology receipt cryptographically attests OpenShell authority. Native sandbox identity, OpenClaw run/session identifiers, tool-call records, and raw operational paths remain in private competition custody rather than this public repository.

## Prior local attempt

An earlier local Nemotron attempt produced genuine OpenClaw `exec` and `read` events and independently verifiable evidence, but timed out before a final completion response. It is retained as historical evidence, not counted as the current clean R209 turn.

## Remaining external gates

- Capture a short real screen recording of the allowed OpenClaw/OpenShell workflow.
- Same-workflow correlation was subsequently established in R213; see below.
- Publish only the sanitized implementation and synthetic fixtures after human authorization.
- Submit the official DEV post and complete the NVIDIA OpenShell feedback survey if entering the North Pole Security award.

No public submission or video is claimed here.

## Subsequent same-workflow qualification

The recorded R213 OpenClaw workflow executed the native OpenShell runner, metadata witness and independent verifier, each with exit code zero. Native L7 policy logs correlated the allowed GET /v1/models (200) and denied GET /api/tags (403) with the execution window. The examined source remained clean. This demonstrates path-scoped network enforcement, not universal isolation or cryptographic execution attestation. The evidence receipt retains native_execution_verified=false and authority_attested=false. Video and submission were pending at R209; both are now published (see `R240_SUBMISSION_RECONCILIATION.md`).
