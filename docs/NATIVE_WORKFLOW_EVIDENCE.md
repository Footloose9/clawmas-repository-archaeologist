# Native OpenClaw workflow: observed evidence and reproduction boundary

The recorded cloud OpenClaw model was openai/gpt-5.6-luna. Its exec tool invoked the native OpenShell CLI through WSL. The model itself did not run inside the protected sandbox.

Observed sequence: native sandbox exec ran the archaeology runner, metadata witness and verifier; source status was captured; existing evidence was downloaded to a fresh Linux staging directory and copied without overwriting; OpenClaw read the delivered report; artifact hashes and marker identity were checked. All three native operations exited zero. Transport quoting and receipt metadata required correction without rerunning the analysis.

## Correlated supervisor observations (UTC, December 17, 2026)

| Event | Time |
|---|---|
| Relay opened | 23:58:04.389 |
| Runner output completed | 23:58:04.489748 |
| GET /v1/models allowed | 23:58:08.762 |
| GET /api/tags denied | 23:58:09.688 |
| Verifier output completed | 23:58:09.727918 |
| Relay closed | 23:58:17.040 |

The recorded L7 denial reason was `GET /api/tags not permitted by policy`. Both metadata response bodies were discarded. This table is a sanitized transcription of historical evidence, not a raw supervisor log or signed attestation.

The three branches dual-budget, phase-observability and timeout-budget were distinct from baseline. The examined source remained clean. Receipt fields native_execution_verified and authority_attested remain false.

Historical report SHA-256: 77b1430b0aae00f753d6db5233dc2ae623bbba17ba0fed05a19e45da644173a3.

The public deterministic workflow is documented in README. A portable native OpenClaw configuration and independently executable integration recipe remain outstanding; this evidence summary does not claim they are complete.
