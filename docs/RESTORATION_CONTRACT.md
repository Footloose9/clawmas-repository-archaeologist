# Restoration Architect Contract (companion stage)

Status: separate working contract for the write-capable companion stage. It is not part of the baseline read-only archaeologist and adds no authority to it. The baseline read-only contract in [OPEN_SOURCE_CONFORMANCE.md](OPEN_SOURCE_CONFORMANCE.md) continues to govern `tools/archaeologist.py`, `tools/recoverable_run.py`, `tools/archaeologist.py --verify`, and evidence publication.

## Why a separate contract exists

`docs/OPEN_SOURCE_CONFORMANCE.md` states: "Any future write-capable integration requires a separate explicit contract, authorization boundary, and review. It must not be inferred from the baseline tool." This document is that contract for `tools/restoration_architect.py` (the "Yang"). The restoration stage is opt-in, post-archaeology, and never mutates an examined repository.

## Identity and authority boundary

- Component: `tools/restoration_architect.py`, manifest schema `clawmas.archaeologist.restoration.v1`, CLI `--repo <source> --bundle <evidence> --output <dir> [--check <command>]`.
- Authority: none over the examined repository, its worktree, index, refs, objects, remotes, or configuration.
- Write capability is confined to three locations:
  1. a disposable clone created under the process temp directory (private, removed after planning);
  2. the caller-authorized `--output` directory, which must be separate from the source repository (an output path inside the source is refused with exit 2);
  3. no other writes; no network operations; no remote access.
- The examined source is fingerprinted (SHA-256 over HEAD and refs) and its HEAD recorded before and after. The plan records `source_repository_mutated: false` and identical before/after fingerprints. If they differ, the run fails rather than publishing a plan.
- Nothing is ever auto-merged, cherry-picked, moved, or deleted in the source repository. Every merge, cherry-pick, and patch check occurs only inside the disposable clone. Applying any produced patch to a real repository is a human decision.

## Input gate

The stage accepts only an evidence bundle that the read-only verifier re-verifies against the live source repository (`verify_bundle(..., rederive=True)`). If the report differs from live re-derivation (for example a self-consistent forgery), the architect exits 2 with `Report content differs from live re-derivation` and writes no plan. It consumes the committed receipt/report; it does not re-run the archaeology itself.

## Dispositions (classification, not action)

Each branch in the verified census receives exactly one disposition: `restoration_candidate` (unique commits absent from baseline that trial-integrate cleanly), `candidate_for_human_choice` (content-equivalent alternatives or incomplete ancestry that must not be auto-chosen), `requires_human_merge_resolution` (trial conflict; conflict paths recorded, nothing forced), `archive_content_equivalent` (content already present), `archive_no_restoration` (ancestry, same head, or already reverted). A disposition is an evidence-backed proposal, not an authority decision.

## Contents of the plan

- `manifest.json` — schema, summary counts, per-branch disposition entries (branch, head, merge base, classification, unique commit IDs, recovery review gate, reason, conflict paths, files, patch path, integration commit), integration record (base, branch, head, tree, changed files, integrated branches, patch path), invariants (auto flags, human_application_required, source head/fingerprint before/after, source_repository_mutated, trial_state), archaeology record (baseline branch/head, branch count, bundle stage, bundle verification boolean, report/receipt SHA-256), optional validation record, elapsed seconds.
- `RESTORATION.md` — human-readable table of the same dispositions and rationale.
- `patches/` — per-candidate patches plus cumulative `patches/restoration-integration.patch`.

The cumulative patch is proven, not asserted: after trial integration, the diff is reset away, applied to the baseline in the disposable clone, and the resulting Git tree hash must equal the trial-integrated tree hash. Both are recorded in the manifest.

## Optional validation command

`--check "<command>"` runs the caller-supplied command inside the restored disposable clone only (for example a compile check) and records its exit code and output in `validation`. This is deliberate execution of caller-provided text: it is not repository content execution performed by the baseline tool, it is never run against the source repository, and it is off unless the caller supplies it.

## Refusal and failure states

Exit 2 with a `restoration_architect: ...` message when: the bundle fails verification or live re-derivation; `--output` is inside the source; required arguments are missing or paths are invalid. Conflicts do not abort the plan; they become `requires_human_merge_resolution`. A timeout in a presentation adapter marks the stage failed and publishes nothing new. Plans are written only after successful completion.

## Scope limits and honesty

- Patches carry literal branch content. They are not semantic conflict resolutions and do not settle competing constants, duplicate concepts, or intent; anything uncertain remains a candidate, an alternative, or a human-merge packet. A patch that compiles is not thereby correct to ship.
- The stage does not establish authorship, originality, legal ownership, maliciousness, safety, or deletion authority.
- The synthetic judge fixture and its test suite are evidence about that fixture and this implementation, not about arbitrary repositories.
- This contract covers the component at the reviewed commit; subsequent changes require renewed review.
