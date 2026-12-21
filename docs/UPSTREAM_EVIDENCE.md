# Evidence on real upstream repositories

This note records what was run against the real upstream repositories, not synthetic copies. The code is unmodified upstream code; the tool only reads it and writes outside the source. No upstream code was copied into this repository, and no upstream pull request is claimed by this note.

## `openclaw/mcporter` (GitHub redirects `steipete/mcporter` → `openclaw/mcporter`)

- Clone used: the local upstream checkout under `R234_UPSTREAM_RUNS/src/mcporter`, at local `main` `0ece5428f4c83bd3883ae463a8f73a33606a615c` (the clone had not been updated when the dossier was produced). Upstream `main` has since moved to `5eae4c34`; the dossier remains a valid snapshot of the clone that was audited.
- Before the candidate-patch fix: 21 patches, 20 `candidate_for_human_choice` entries. Candidate patches totaled **302,380,587 bytes**, largest **36,501,124 bytes** (`fix/numeric-string-coercion`); the first, `chore/setup-baseline-20260522`, was **35,854,877 bytes** for 10 files / 2,135 lines. That size came from a two-dot diff against `main`, which pulled in the reverse of hundreds of later commits.
- After the fix (`49bed84`): 21 patches, 20 candidates; candidate patches total **878,125 bytes**, largest **257,192 bytes** (`validation/emudhra-windows-20261023`); `chore/setup-baseline-20260522` is **89,821 bytes**. `ra verify` exits 0 with `"verified": true`; `ra gate --dossier` exits 0 with `"passed": true`.
- The same clone has 20 branches not merged into `main`; several carry open PRs (`security/browser-relay-port-binding-20261208` → #539, `openclaw/relay-v3-grace-companion` → #545), and two carry closed PRs (#216 for the `clawsweeper` branch, #293 for the OAuth alias branch). The dossier is evidence of local history, not a claim that every branch should be restored.

## `ai-openshell/openshell` (CNCF; `NVIDIA/OpenShell` redirects here)

- Clone used: `R234_UPSTREAM_RUNS/src/openshell`, HEAD `cc422a58be8d32c3909c9ac1679cb73506bd102e` (2026-12-19), 531 local branches.
- The full dossier manifest is 444,005 bytes; the exhibit is 91,297,694 bytes (sha256 `0612169d14069ed2c7cf1be5148135697de73efad1907aff242641722190648e`); the restoration manifest sha256 is `4856bd86f0228a46eb8b30bba21d7588d29ddd9bc0e24d838ad72a520cb14df7`.
- Restoration summary: 525 patches, 524 `candidate_for_human_choice`, 6 `archive_no_restoration`; `verification.re_derived_from_live_repository: true`; `native_execution: null`. The restoration directory was about 24 GB, so this note cites counts and hashes rather than shipping that output.
- This is a census/restoration, **not** a native OpenShell execution attestation. The award evidence for OpenShell is the separate egress witness (approved `GET /v1/models` 200, denied `/api/tags` 403) and the tamper-rejected bundle (exit 2), not this dossier.

## Ground-truth fixture

`tools/generate_judge_ground_truth.py` plus `ra dossier` produces 5 patches; `ra verify` and `ra gate` exit 0. That fixture is synthetic and is used only for the judge flow.

## What this note does not claim

- No upstream pull request, merge, or acceptance is claimed.
- No native OpenShell execution is claimed by the OpenShell dossier.
- No private data, credentials, or local paths are published here; the clone paths are local evidence, not part of the submission artifact.

## Suggested next upstream actions

- For `ai-openshell/openshell`: the 4554 migration links are already current in `main`; the recent no-open-PR branches are mostly docs/config/CI and belong to their authors. A safe next step is an issue referencing one such branch with the RA evidence, or a fresh, authored PR from a reproduced bug — not a cherry-pick of another contributor's commits.
- For `openclaw/mcporter`: the real fix branches already have open/closed PRs. A safe next step is a fresh issue or a small authored PR from a reproduced failure; the `maintenance/...recovery3` and `wip/recovered-stash` branches are CI/release proof or large refactors, not clean orphan fixes.