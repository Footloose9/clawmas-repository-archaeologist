# Evidence on real upstream repositories

This note records what was run against the real upstream repositories, not synthetic copies. The code is unmodified upstream code; the tool only reads it and writes outside the source. No upstream code was copied into this repository, and no upstream pull request is claimed by this note.

## `openclaw/mcporter` (GitHub redirects `steipete/mcporter` → `openclaw/mcporter`)

- Clone used for the first dossier: a local checkout whose `main` was `0ece5428f4c83bd3883ae463a8f73a33606a615c` (the clone had not been updated when the dossier was produced). Upstream `main` has since moved on; the fresh-clone re-run below records a later snapshot.
- Before the candidate-patch fix: 21 patches, 20 `candidate_for_human_choice` entries. Candidate patches totaled **302,380,587 bytes**, largest **36,501,124 bytes** (`fix/numeric-string-coercion`); the first, `chore/setup-baseline-20260522`, was **35,854,877 bytes** for 10 files / 2,135 lines. That size came from a two-dot diff against `main`, which pulled in the reverse of hundreds of later commits.
- After the fix (`49bed84`): 21 patches, 20 candidates; candidate patches total **878,125 bytes**, largest **257,192 bytes** (`validation/emudhra-windows-20261023`); `chore/setup-baseline-20260522` is **89,821 bytes**. `ra verify` exits 0 with `"verified": true`; `ra gate --dossier` exits 0 with `"passed": true`.
- The same clone has 20 branches not merged into `main`; several carry open PRs (`security/browser-relay-port-binding-20261208` → #539, `openclaw/relay-v3-grace-companion` → #545), and two carry closed PRs (#216 for the `clawsweeper` branch, #293 for the OAuth alias branch). The dossier is evidence of local history, not a claim that every branch should be restored.

### Fresh-clone re-run (2026-12-22)

On 2026-12-22 the repository was cloned again, unmodified, with no stored credentials. Its `main` was `9c7d15d588eba9d87eb010b146053d7e9294fd17`. Every `refs/remotes/origin/*` branch (except `origin/HEAD`) was materialised as a local branch, giving 19 local branches, and `ra dossier <clone> --out <dossier> --baseline main` was run.

- Exit 0 in **61.4 s**; disposition `needs_review`; **19 patch files** (18 candidate patches plus an empty `restoration-integration.patch`); **18 `candidate_for_human_choice`** entries.
- Candidate patches total **649,227 bytes**; largest **257,192 bytes** (`validation/emudhra-windows-20261023`), smallest **551 bytes**.
- `source_mutated: false`; refs and HEAD were identical before and after. The integration branch was created empty and no source branch was merged or deleted.
- `ra verify <clone> --bundle <dossier>/analysis/evidence` exited 0 with `"verified": true`; `ra gate --dossier <dossier>` exited 0 with `"passed": true`.
- SHA-256: `manifest.json` `9bab9a1e8fc53ec82c33112dd881f8e326cb475b4e2d0e6d755eb38f1b488896`; `restoration/manifest.json` `5a60c46532bd2811262f760666d97af692e65e0e89b7c43f5319b7df95f2ad70`; `analysis/exhibit.html` `a177b1961d81f28f9ba28b85d8817194f0a41b4c3bb4fd826d74b61326406a2a`.

The counts differ from the first snapshot above because upstream `main` moved between runs (20 unmerged branches then, 18 now). The largest patch and its branch name are unchanged. These numbers describe the newer snapshot only; neither run is a claim about upstream acceptance.

## `ai-openshell/openshell` (CNCF; `NVIDIA/OpenShell` redirects here)

- Clone used for the first dossier: a local copy at HEAD `cc422a58be8d32c3909c9ac1679cb73506bd102e` (2026-12-19), 531 local branches.
- The full dossier manifest is 444,005 bytes; the exhibit is 91,297,694 bytes (sha256 `0612169d14069ed2c7cf1be5148135697de73efad1907aff242641722190648e`); the restoration manifest sha256 is `4856bd86f0228a46eb8b30bba21d7588d29ddd9bc0e24d838ad72a520cb14df7`.
- Restoration summary: 525 patches, 524 `candidate_for_human_choice`, 6 `archive_no_restoration`; `verification.re_derived_from_live_repository: true`; `native_execution: null`. The restoration directory was about 24 GB, so this note cites counts and hashes rather than shipping that output.
- This is a census/restoration, **not** a native OpenShell execution attestation. The award evidence for OpenShell is the separate egress witness (approved `GET /v1/models` 200, denied `/api/tags` 403) and the tamper-rejected bundle (exit 2), not this dossier.

### Fresh-clone analyze (2026-12-22)

A fresh unmodified clone of `ai-openshell/openshell` at `main` `84d1a4390999542bff8172ea05cfe0bbf7fe101a` (536 local branches) was analysed with `ra analyze <clone> --out <dir> --baseline main`.

- Exit 0 in **896.6 s**; 535 branches excluding the baseline; **18,446 cross-branch content-equivalence** and 20,768 snapshot-equivalence groups.
- The census report is about 704 MB and the exhibit 91,633,630 bytes (SHA-256 `e0bca3d7555c51591e2d6bc5a3e240b22d0f6ccc1a1a89c6d0b418bbeb345a72`); workflow `success: true`, `evidence.valid: true`, `report.json` SHA-256 `fccbca808855cd304231d1613aaade13e7fe0cf6fe51b987327478b9285d6c91`.
- HEAD and all 536 refs were identical before and after and the working tree stayed clean. `analyze` is census-only: it produces no patch files and no restoration plan, and the source repository is never modified.

## Ground-truth fixture

`tools/generate_judge_ground_truth.py` plus `ra dossier` produces 5 patches; `ra verify` and `ra gate` exit 0. That fixture is synthetic and is used only for the judge flow.

## What this note does not claim

- No upstream pull request, merge, or acceptance is claimed.
- No native OpenShell execution is claimed by the OpenShell dossier.
- No private data, credentials, or local paths are published here; local checkout paths are deliberately omitted.

## Private dogfood (aggregate only, 2026-12-22)

Four private repositories (names, paths, branch names and outputs withheld) were audited read-only with a clean install of `repository-archaeologist` 1.0.0. Together they contained 75 non-baseline branches: 74 classified `candidate_for_human_choice` and 1 classified `archive_no_restoration`. No branch was merged, deleted or pushed; `invariants.source_repository_mutated` was `false` in every manifest, and refs and HEAD were identical before and after. Only these aggregate counts are published; none of the private outputs is included in this repository.

## Suggested next upstream actions

- For `ai-openshell/openshell`: the 4554 migration links are already current in `main`; the recent no-open-PR branches are mostly docs/config/CI and belong to their authors. A safe next step is an issue referencing one such branch with the RA evidence, or a fresh, authored PR from a reproduced bug — not a cherry-pick of another contributor's commits.
- For `openclaw/mcporter`: the real fix branches already have open/closed PRs. A safe next step is a fresh issue or a small authored PR from a reproduced failure; the `maintenance/...recovery3` and `wip/recovered-stash` branches are CI/release proof or large refactors, not clean orphan fixes.