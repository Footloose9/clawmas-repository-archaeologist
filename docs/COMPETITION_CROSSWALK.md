# Official competition crosswalk

**Status:** release support document; the entry is published on DEV (article `5331792`).

Sources verified 2026-12-17; publication status refreshed 2026-12-23:

- [Challenge page](https://dev.to/challenges/openclaw-2026-12-16)
- [Contest-specific rules](https://dev.to/page/openclaw-2026-12-16-contest-rules)
- [General official rules](https://dev.to/page/official-hackathon-rules)
- [OpenShell feedback survey](https://dev.to/survey/openshell-feedback-survey-9c7dbf60)
- [OpenShell guide](https://docs.openclaw.ai/gateway/openshell)

## Mandatory entry requirements

| Requirement | Evidence or status |
|---|---|
| Submit during the entry period | Deadline is **2026-12-23 23:59 PST**. Entry published on DEV 2026-12-21. |
| One entry, one main track | Live post names **Workshop Wonders**; one entry under the author account. |
| DEV post using the template and `#openclawchallenge` | Live post `5331792` uses the submission template and tag `#openclawchallenge`. `docs/DEV_ENTRY_DRAFT.md` is historical. |
| Meaningful OpenClaw use | R209 records cloud OpenClaw `exec` and `read`, independent verification, and a final response. Receipt-level native execution and authority remain false. |
| Short demo video | Published 4:57 demo linked from the post; runbook in `docs/DEMO_RUNBOOK.md`. On-screen status cards show the older `cf99137` / 141-test snapshot, which the post discloses. |
| Explain how OpenClaw fits and how to try it | README, qualification docs, and runbook cover this. |
| Disclose model provider, third-party code, pre-existing work, and paid services | Live post discloses the cloud provider and synthetic/public scope. |
| No private data, credentials, secret keys, or unauthorized code/data | Synthetic public fixtures are used; six public-candidate docs were sanitized for the public release. |
| Testing credentials/instructions if login is required | No login is required by the synthetic workflow. |
| Project built for this contest | Local project history begins 2026-12-16 21:38 EST, during the entry period; eligibility remains the entrant's legal determination. |
| Participant eligibility | Official rules require age of majority/18+, an active DEV account, internet access, and exclude listed jurisdictions and disqualified relationships. Verify privately; do not publish personal details. |

A public repository or ClawHub skill is strongly encouraged but is not mandatory for entry validity. The public GitHub repository is pushed and its code/test record is described in the README.

## Optional North Pole Security award

This is a separate sponsor award, not a mandatory requirement for the Workshop Wonders entry. To enter it, the submission must say so, the video must show OpenShell completing a real task while blocking action outside approved permissions, and the OpenShell feedback survey must be submitted by the deadline. The award also has a separate legal-residency list.

Current evidence supports:

- OpenShell allowed a source-bound read-only archaeology workflow.
- The metadata witness observed `/v1/models` HTTP 200 and `/api/tags` HTTP 403, with no inference or writes.
- A private read-only supervisor-log probe now attributes the metadata denial to the OpenShell L7 policy. Exact correlation to the R209 OpenClaw task is not established, and no filesystem-denial record is claimed.

Therefore the sponsor entry has a published video showing the scoped OpenShell metadata boundary (`GET /v1/models` 200, `GET /api/tags` 403). Whether the NVIDIA OpenShell feedback survey was submitted is tracked privately and is not asserted here. Supervisor attestation is an internal evidence-strengthening objective, not a general competition gate.

## Judging advantages, not mandatory gates

The official judging criteria are meaningful OpenClaw use, practical usefulness, and clarity of the demo/write-up. Workshop Wonders additionally emphasizes complexity of the problem and productivity gains. The strongest substantiated differentiators are:

- Evidence-first Git archaeology instead of filename or byte-only comparison.
- Conservative classification that preserves independently valuable history.
- Independently verifiable receipts and no-overwrite evidence publication.
- Offline, reproducible synthetic judge fixtures.
- Explicit separation of tool execution, evidence integrity, and authority claims.

## Internal qualification standards

These exceed the official minimum and should not be presented as official requirements:

- R209 report, receipt, marker, and source-context reconciliation.
- Full regression: 67 passed, 3 Linux-only skips (historical R209).
- Targeted adversarial regression: 52 passed, 3 Linux-only skips, 0 failures (historical R209).
- Current hardening increment at `6151b17`: full suite 211 tests, OK, 3 skipped, RC=0; CI run 51247306142 passed. It integrates the structured/legacy fingerprint gate fix and evidence-escaping hardening on top of `9256bb6` (inert Markdown rendering) and `88fc715`. The live DEV post cites `6151b17`/211 and discloses the video's earlier `cf99137`/141-test on-screen snapshot; see `docs/R240_SUBMISSION_RECONCILIATION.md`.
- Independent verifier exit 0.
- No automatic merge, deletion, reset, prune, or publication path.
- Exact same-workflow native denial-record correlation, screen recording, and a clean release commit.

## Optional evidence enhancements

- Public curated agent session.
- Native supervisor denial receipt or equivalent gateway correlation.
- NVIDIA optional focus group.
- X/social sharing.
- Reproducible isolated release checkout and recorded environment receipt.

These improve confidence or presentation but must not be mislabeled as competition requirements.

## Subsequent same-workflow qualification

The recorded R213 OpenClaw workflow executed the native OpenShell runner, metadata witness and independent verifier, each with exit code zero. Native L7 policy logs correlated the allowed GET /v1/models (200) and denied GET /api/tags (403) with the execution window. The examined source remained clean. This demonstrates path-scoped network enforcement, not universal isolation or cryptographic execution attestation. The evidence receipt retains native_execution_verified=false and authority_attested=false. Video and submission are published; survey submission is not asserted here.
