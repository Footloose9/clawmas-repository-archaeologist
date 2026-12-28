# Portfolio restoration priority R001

Status: evidence register only. No branch, patch, dependency, merge, deletion, or publication action is authorized by this file.

Resolved against live public refs on **2026-12-26 America/New_York**. The register consumes the seven historical candidates in the central restoration ledger and binds each candidate to the current public baseline where a public ref exists.

## Disposition

| Priority | Repository | Historical candidate | Historical disposition | Live ref | Current equivalence | Required action |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | ACPX | `fix/acpx-1005-preserve-config-values` | superseded | available | unverified | verify successor behavior; do not replay |
| 2 | ACPX | `SDK 2.7.0` | superseded | historical label only | unverified | recover source identity before comparison |
| 3 | ACPX | `development-f97df933f4` | superseded | historical label only | unverified | recover source identity before comparison |
| 4 | ACPX | `production-a22bb93b48` | superseded | historical label only | unverified | recover source identity before comparison |
| 5 | Agent Conformance Lab | `docs/agent-conformance-mission` | integrated | available; ancestor of main | unverified | verify retention; do not replay |
| 6 | Agent Conformance Lab | `feat/public-research-website-r001` | integrated | available; ancestor of main | unverified | verify retention; do not replay |
| 7 | Pro Se Legal Assistant | `research/r011-temporal-source-lineage` | integrated | available; ancestor of main | unverified | verify retention; do not replay |

The live ACPX branch is two commits ahead of its merge base and 186 commits behind current `main`; its canonical GitHub-compare patch identity is recorded in the JSON register. The other three ACPX labels did not resolve to public refs during this pass, so no patch identity is invented.

## Dependency boundary

The register includes dependency context for every candidate. ACPX’s current public runtime is Node \`>=22.13.0\` with pnpm \`11.29.1\`, backed by \`package.json\`, \`pnpm-lock.yaml\` and \`pnpm-workspace.yaml\`. The live ACPX candidate declares no new package dependency in the candidate comparison. Agent Conformance Lab’s core is Python-standard-library based, with its separate harness npm surface declared and lockfile-backed. Pro Se Legal Assistant declares no package manifest in the reviewed public head.

No dependency is imported, vendored, or hidden by this register. A future implementation PR must update the repository’s own manifest and lockfile when a real dependency is required, then pass its native CI.

## Evidence rules

- Historical short hashes and candidate names are not executable identities.
- An integrated candidate is not a restoration candidate merely because its old branch still exists.
- “Superseded” means a reported successor exists; it does not prove behavioral equivalence.
- A missing public ref is recorded as unresolved, not guessed.
- Current source retention and successor behavior require separate revision-bound verification.
- The preservation branches and competition history remain untouched.

See [portfolio-restoration-priority-r001.json](../research/portfolio-restoration-priority-r001.json) for the machine-readable register.

---

## R002 current-head reconciliation — 2026-12-28 America/New_York

This addendum re-resolves every historical candidate against the current public default-branch head. It preserves the R001 historical identities and patch digest; it does not replay, merge, delete, or apply any candidate.

| Candidate | Current baseline | Candidate ref/head | Current comparison | Disposition |
| --- | --- | --- | --- | --- |
| ACPX: fix/acpx-1005-preserve-config-values | main @ 2fa8c2fc5a43bc2195dfd82348f1ad7a43be7d79 | branch @ 613e95c641a623d51710b8ee7b3ad954b3ae66b4 | diverged from merge-base 48c1615057ae43893f80868f81cd3ee0445eb0ae; 2 ahead, 191 behind; 19 changed files | RESTORATION REVIEW REQUIRED. The historical branch remains public, but its old patch identity is not a current-main merge candidate. Rebase/reproduce behavior and requalify against current ACPX before any PR. |
| Agent Conformance Lab: docs/agent-conformance-mission | main @ b5b5cf0df88312e7737c685a6b7f7272d055d3f0 | branch @ 95697c81edb7f56638d2e801ea21ec3ccf98b5b0 | ancestor; 0 ahead, 977 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |
| Agent Conformance Lab: feat/public-research-website-r001 | main @ b5b5cf0df88312e7737c685a6b7f7272d055d3f0 | branch @ a3a683a0040084c5ae8f8471a2bcd26b41875bdc | ancestor; 0 ahead, 979 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |
| Pro Se Legal Assistant: research/r011-temporal-source-lineage | main @ 8970a57db1d52cd3d5704a12c5cdaf98192d5503 | branch @ adabc05ba041480ec255beecbbdd46129fd30e07 | ancestor; 0 ahead, 50 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |

### R002 decision

Only the ACPX historical branch still contains unique commits relative to current main, and it has materially diverged from current main. Its R001 patch digest was calculated against the historical baseline, so it is not a current-base patch digest and must not be used as merge evidence. The three integrated candidates have no unique current-main diff and therefore require no restoration action.

The next eligible restoration action is a narrow, source-bound ACPX successor-behavior review. It must:

- start from the current ACPX main above;
- compare the historical branch or its reported successors without assuming equivalence;
- preserve exact changed paths and the historical patch identity;
- add focused regression tests for the actual behavior under review;
- submit a normal PR with current-base hosted CI; and
- remain subject to independent source/rights/review and post-merge verification.

No branch, dependency, workflow, protection setting, merge, deletion, or publication action was taken by this reconciliation.
