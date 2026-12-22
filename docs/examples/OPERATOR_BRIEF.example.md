<!-- Sanitized copy of the OPERATOR_BRIEF.md written by the OpenClaw agent (session r230-skill-live-1) during the recorded run on 2026-12-20. Only the local machine paths were replaced with placeholders; counts, digests and rows are unchanged. -->

# Operator Brief

## Repository

- Path: `/path/to/repo`
- Baseline branch: `main`
- HEAD commit: `dbf00bf877ee4fdaab63ec436a45507e22d50c07`

## Engine

- `repository-archaeologist 1.0.0`

## Disposition

`needs_review`

## Findings

- `archive_content_equivalent`: 2
- `archive_no_restoration`: 3
- `candidate_for_human_choice`: 2
- `requires_human_merge_resolution`: 1
- `restoration_candidate`: 2

## Review table

| Branch | Disposition | Reason | Patch |
|---|---|---|---|
| `diverged-feature` | `requires_human_merge_resolution` | `trial_merge_conflict` | - |
| `parallel-alt-a` | `candidate_for_human_choice` | `cross_branch_content_equivalence;standalone_candidate_against_baseline` | `patches/candidate-parallel-alt-a.patch` |
| `parallel-alt-b` | `candidate_for_human_choice` | `cross_branch_content_equivalence;standalone_candidate_against_baseline` | `patches/candidate-parallel-alt-b.patch` |
| `same-path-conflict` | `restoration_candidate` | `unique_commits_absent_from_baseline` | `patches/09-same-path-conflict.patch` |
| `unique-feature` | `restoration_candidate` | `unique_commits_absent_from_baseline` | `patches/10-unique-feature.patch` |

## Integrity

- `invariants.source_repository_mutated`: `false`
- `verification.re_derived_from_live_repository`: `true`
- Evidence bundle: `/path/to/repo.dossier-01/analysis/.archaeology-bundle-f41b058db98aa76a80a7edf211d616bb`
- `analysis/evidence.commit` digest: `f5a5d8445b9ad2e22bfe7f14746e32fd150d20fa00619b99bfd5f5136c29e0d8`

## Not done

No branch was merged, deleted, moved or pushed. The source repository was not modified.

## Next step for the owner

Read `restoration/RESTORATION.md`, review `restoration/patches/`, and apply only the patches the owner chooses on a scratch branch.
