# Official competition crosswalk

**Status:** private release-candidate support document; no submission has been made.

Sources verified 2026-12-17:

- [Challenge page](https://dev.to/challenges/openclaw-2026-12-16)
- [Contest-specific rules](https://dev.to/page/openclaw-2026-12-16-contest-rules)
- [General official rules](https://dev.to/page/official-hackathon-rules)
- [OpenShell feedback survey](https://dev.to/survey/openshell-feedback-survey-9c7dbf60)
- [OpenShell guide](https://docs.openclaw.ai/gateway/openshell)

## Mandatory entry requirements

| Requirement | Evidence or status |
|---|---|
| Submit during the entry period | Deadline is **2026-12-23 23:59 PST**. Not submitted. |
| One entry, one main track | Draft names **Workshop Wonders**. Human confirmation still required. |
| DEV post using the template and `#openclawchallenge` | `docs/SUBMISSION_DRAFT.md` is prepared; no post exists. |
| Meaningful OpenClaw use | R209 records cloud OpenClaw `exec` and `read`, independent verification, and a final response. Receipt-level native execution and authority remain false. |
| Short demo video | Not recorded. The runbook is in `docs/DEMO_RUNBOOK.md`. |
| Explain how OpenClaw fits and how to try it | README, qualification docs, and runbook cover this. |
| Disclose model provider, third-party code, pre-existing work, and paid services | Draft discloses the cloud provider and synthetic/public scope; final human review required. |
| No private data, credentials, secret keys, or unauthorized code/data | Synthetic public fixtures are used; six public-candidate docs were sanitized. Human release review remains required. |
| Testing credentials/instructions if login is required | No login is required by the synthetic workflow. |
| Project built for this contest | Local project history begins 2026-12-16 21:38 EST, during the entry period; eligibility remains the entrant's legal determination. |
| Participant eligibility | Official rules require age of majority/18+, an active DEV account, internet access, and exclude listed jurisdictions and disqualified relationships. Verify privately; do not publish personal details. |

A public repository or ClawHub skill is strongly encouraged but is not mandatory for entry validity. The intended repository is the public GitHub project, pending authorization to push the candidate.

## Optional North Pole Security award

This is a separate sponsor award, not a mandatory requirement for the Workshop Wonders entry. To enter it, the submission must say so, the video must show OpenShell completing a real task while blocking action outside approved permissions, and the OpenShell feedback survey must be submitted by the deadline. The award also has a separate legal-residency list.

Current evidence supports:

- OpenShell allowed a source-bound read-only archaeology workflow.
- The metadata witness observed `/v1/models` HTTP 200 and `/api/tags` HTTP 403, with no inference or writes.
- A private read-only supervisor-log probe now attributes the metadata denial to the OpenShell L7 policy. Exact correlation to the R209 OpenClaw task is not established, and no filesystem-denial record is claimed.

Therefore the sponsor entry is **not yet video-ready**. Supervisor attestation is an internal evidence-strengthening objective, not a general competition gate; the final sponsor decision should be based on whether a real, attributable blocked operation can be shown in the required video.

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
- Current hardening increment at `9256bb6`: full suite 208 tests, OK, 3 skipped, RC=0; CI run 51231793941 passed. It adds inert Markdown rendering for untrusted restoration evidence names; `88fc715` remains the prior reviewed record. The live DEV post still cites `69048f2`/183; see `docs/R240_SUBMISSION_RECONCILIATION.md`.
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

The recorded R213 OpenClaw workflow executed the native OpenShell runner, metadata witness and independent verifier, each with exit code zero. Native L7 policy logs correlated the allowed GET /v1/models (200) and denied GET /api/tags (403) with the execution window. The examined source remained clean. This demonstrates path-scoped network enforcement, not universal isolation or cryptographic execution attestation. The evidence receipt retains native_execution_verified=false and authority_attested=false. Video and submission remain pending.
