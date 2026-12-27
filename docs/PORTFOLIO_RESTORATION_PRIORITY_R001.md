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
