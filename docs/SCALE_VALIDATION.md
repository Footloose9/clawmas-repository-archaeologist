# Scale validation: local corpus dogfood

This note records a read-only validation of the archaeologist and restoration architect beyond the synthetic fixture. The corpus itself is private and local; only aggregate results are published here.

## Scope and method

- Census: 1,528 local Git checkouts/worktrees on the owner workstation, grouped by root-commit sets into 196 distinct repository lineages.
- Analyzable corpus: **188 lineages** — 13 GitHub-hosted repositories and 175 local-only lineages. Eight detached-HEAD checkouts with zero branch refs were excluded because the read-only tool requires a real baseline branch and must not create refs in the source.
- For each lineage, `tools/recoverable_run.py --repo <source> --bundle <outside> --baseline <branch>` produced an evidence bundle and verified it by live re-derivation before returning. The restoration stage was run only when the census found non-baseline branches; it re-verifies the bundle by re-derivation, clones into a disposable temporary directory, and writes a disposition plan and patches outside the source.
- Standalone `--verify` was not repeated in bulk runs because the same re-derivation is already enforced at the end of `run()` and again at the restoration gate.

## Results

- **188 / 188** planned lineages attempted: **185 completed** the full pipeline, **3 failed closed** because the local repository was missing a referenced Git blob object (no partial or forged evidence was written).
- **64 lineages** contained fossils: **1,013 non-baseline branches** examined.
- **64 / 64** restoration plans verified all invariants: source head and fingerprint identical before/after, `source_repository_mutated: false`, `auto_merge_in_source: false`, `auto_delete_in_source: false`, `human_application_required: true`, disposable trial clone removed.
- Dispositions across 1,013 branches: `candidate_for_human_choice` 607, `archive_no_restoration` 336, `restoration_candidate` 53, `requires_human_merge_resolution` 9, `archive_content_equivalent` 8.
- **724 patch files** (per-candidate plus cumulative integration patches, about 1.53 GB) were emitted into plan outputs. Nothing was applied to any source repository.
- The largest repository in the corpus (813 non-baseline branches) completed the archaeologist stage in 593.5 s and the restoration stage in 420.3 s; a six-branch, 225-file repository analyzed in about 5.5 s. Blob digests are read through one `git cat-file --batch` process per analysis instead of spawning one Git process per blob.
- Test suite after these changes: **84 passed, 0 failed** (`python3 -m unittest discover -s tests`, WSL Ubuntu, 33.9 s).

## Dogfood findings that changed the tools

- **Batched blob reads**: per-blob subprocess spawning made multi-branch repositories take minutes per pass; `tools/archaeologist.py` now reads blobs through one batched `cat-file` process while preserving the exact digest output and fail-closed missing-blob error.
- **Incomplete history is not archive evidence**: shallow repositories exposed a case where a branch with no observed unique commits was marked `archive_no_restoration` despite `MANUAL_REVIEW_INCOMPLETE_HISTORY`. Those branches are now routed to `candidate_for_human_choice` with reason `incomplete_history_requires_review` and flag `incomplete_history`.

## Boundaries

This validation is evidence that the pipeline works on real repositories without mutating them; it is not a claim that any emitted patch is semantically shippable. Patches carry literal branch content for human review. Repository names, paths, and contents from the private corpus are intentionally not included in this public repository.
