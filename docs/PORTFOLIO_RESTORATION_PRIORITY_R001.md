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

## R002 current-head reconciliation — 2026-12-28T01:46:44Z UTC

This addendum re-resolves every historical candidate against the current public default-branch head. It preserves the R001 historical identities and patch digest; it does not replay, merge, delete, or apply any candidate. The refs and comparisons below are valid only at the timestamp in the heading; this is a bounded public snapshot, not a live pointer.

| Candidate | Current baseline | Candidate ref/head | Current comparison | Disposition |
| --- | --- | --- | --- | --- |
| Historical ACPX labels: `SDK 2.7.0`, `development-f97df933f4`, `production-a22bb93b48` | no public ref resolved | no candidate head | identity unresolved; no comparison possible | UNRESOLVED IDENTITY; DO NOT REPLAY. |
| ACPX: fix/acpx-1005-preserve-config-values | main @ 2fa8c2fc5a43bc2195dfd82348f1ad7a43be7d79 | branch @ 613e95c641a623d51710b8ee7b3ad954b3ae66b4 | diverged from merge-base 48c1615057ae43893f80868f81cd3ee0445eb0ae; 2 ahead, 191 behind; 19 changed files | SUCCESSOR RESOLVED; DO NOT REPLAY. Current-main source readback found the relevant behavior; it does not certify every edge case. |
| Agent Conformance Lab: docs/agent-conformance-mission | main @ b5b5cf0df88312e7737c685a6b7f7272d055d3f0 | branch @ 95697c81edb7f56638d2e801ea21ec3ccf98b5b0 | ancestor; 0 ahead, 977 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |
| Agent Conformance Lab: feat/public-research-website-r001 | main @ b5b5cf0df88312e7737c685a6b7f7272d055d3f0 | branch @ a3a683a0040084c5ae8f8471a2bcd26b41875bdc | ancestor; 0 ahead, 979 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |
| Pro Se Legal Assistant: research/r011-temporal-source-lineage | main @ 7756ed8a88ca38cbc8a6d3273027a1b6ad19e482 | branch @ adabc05ba041480ec255beecbbdd46129fd30e07 | ancestor; 0 ahead, 52 behind; no unique diff | ARCHIVE / RETENTION VERIFIED AT ANCESTRY LEVEL. Do not restore or replay. |

### R002 decision

Only the ACPX historical branch still contains unique commits relative to current main, and it has materially diverged from current main. Its R001 patch digest was calculated against the historical baseline, so it is not a current-base patch digest and must not be used as merge evidence. Current-main source readback in R003 found the relevant successor behavior, so the historical branch is not authorized for replay.

The three integrated candidates have no unique current-main diff and require no restoration action. The three remaining ACPX labels have unresolved public identities and likewise cannot be replayed. Any future work should be ordinary current-main regression review triggered by a reproduced defect, not historical restoration.

No branch, dependency, workflow, protection setting, merge, deletion, or publication action was taken by this reconciliation.

---

## R003 successor resolution for ACPX candidate 1 — 2026-12-28T01:46:44Z UTC

The historical ACPX candidate was not replayed. Its reported successors were resolved against public upstream evidence and the current fork main.

### Upstream successor records

- [openclaw/acpx PR #1045](https://github.com/openclaw/acpx/pull/1045), “fix(cli): send a non-model set value unchanged,” merged as [3b4282d2b8776f1f24474482c6fb65d34b61a768](https://github.com/openclaw/acpx/commit/3b4282d2b8776f1f24474482c6fb65d34b61a768), from exact reviewed head c3abd4ffcfc8dd25393a15eda3995c6acfb97cd2.
- [openclaw/acpx PR #1124](https://github.com/openclaw/acpx/pull/1124), “fix(cli): normalize a padded model selector where the model metadata lives,” merged as [a8f638a10014787c058e63376a65829e53e6d12e](https://github.com/openclaw/acpx/commit/a8f638a10014787c058e63376a65829e53e6d12e), from exact reviewed head f666571b3108b0e70e17dc8ab78e0a76d35e9d22e.

Both merge commits are ancestors of upstream openclaw/acpx main at 1de388d48fa1a820fb49f10b9893e6c05ff0924d. The current upstream main is 59 commits ahead of #1045's merge and 50 commits ahead of #1124's merge, with no commits behind in either comparison.

### Current fork-main source readback

The current fork main is 2fa8c2fc5a43bc2195dfd82348f1ad7a43be7d79. The following public source surfaces contain the successor behavior:

- src/cli/flags.ts, blob b92acd5b6e99baeb09f729f65c33cd64997018ba: parseNonBlankValue rejects only all-blank values and preserves surrounding whitespace.
- src/cli/command-registration.ts, blob cf076e2099ba4b6f5187b3475fe2b13a74384482: the set command uses parseNonBlankValue for the config value.
- src/cli/command-handlers.ts, blob 6e0accba4cd0550c78ad4f3e301c6df552432c9: dispatches normalizeModelSelector intent and preserves non-model values.
- src/acp/model-support.ts, blob 0f201ec806f742e771f79f1dadf7e47841617fe1: modelSelectorValue trims only when the dispatched intent and advertised model-control identity agree.
- src/session/execution/prompt-runner.ts, blob e8a2fbf877fa9fcdb59324b97c4866e90325143d and src/session/queue/ipc.ts, blob ad5d6eee9a78105dbb9c1328f9632aacc3deca7c: the normalization intent travels through direct and queue-owner paths.

### Disposition

Candidate 1 is **successor-resolved; do not restore or replay the historical branch**. This source readback establishes presence of the relevant behavior, not a fresh full-suite execution or an independent semantic certification of every edge case. The prior ACPX #33 merge remains a separate exact-head change.

The seven-candidate restoration ledger therefore has no candidate authorized for branch replay: candidate 1 is successor-resolved; priorities 2–4 remain unresolved historical identities and cannot be replayed; and priorities 5–7 are ancestry-equivalent. The remaining work is ordinary current-main regression review if a concrete defect is reproduced, not historical restoration. No branch, dependency, workflow, protection, merge, deletion, or publication action was taken by this resolution.
