# Scale validation and qualification evidence

This document summarizes the generated qualification evidence for the
repository-archaeologist pipeline. All figures below come from
`tools/qualification_report.py`, which reads the raw corpus result records and
recomputes the aggregates deterministically. The earlier pilot figures are
superseded by the generated report in `docs/QUALIFICATION_REPORT.md` and
`docs/validation/qualification_summary.json`.

## Inputs

| Corpus | Subject | Raw records |
| --- | --- | --- |
| `local` | Deduplicated ordinary Git repositories on the laptop, discovered by filesystem path | `docs/validation/local_results.jsonl` |
| `github_clone` | GitHub-hosted repositories cloned once into a scratch directory, then treated as ordinary local paths | `docs/validation/github_clone_results.jsonl` |

Neither corpus requires a hosting API at analysis time. The GitHub clones are
only a source of local working copies; every analysis, restoration trial and
fingerprint runs against a filesystem path using local Git refs.

Reproduce the aggregates:

```bash
python3 tools/qualification_report.py \
  --corpus local=docs/validation/local_results.jsonl \
  --corpus github_clone=docs/validation/github_clone_results.jsonl \
  --out-dir docs
```

Emitted files: `docs/QUALIFICATION_REPORT.md`,
`docs/validation/qualification_summary.json`,
`docs/validation/case_studies.json`,
`docs/validation/local_records.jsonl` and
`docs/validation/github_clone_records.jsonl` (redacted per-repository
transcripts; the raw `*_results.jsonl` inputs are never overwritten).

## Aggregate results

| Metric | Value |
| --- | ---: |
| Repositories in corpus | 349 |
| Analyses succeeded | 336 (96.28%) |
| Analyses failed closed | 13 |
| Branches analysed | 977 |
| Candidate patches | 415 |
| Evidence bundles | 336 |
| Offline exhibit HTML bytes | 7,174,992 |
| Multi-branch repositories (successful) | 98 |
| Single-branch repositories (successful) | 238 |
| Restoration patch series produced | 94 |
| Restoration skipped below branch threshold | 206 |
| Restorations failed closed | 4 |
| Source repositories mutated | 0 |

Per corpus:

| Corpus | Repositories | Succeeded | Failed | Branches | Candidate patches | Exhibit bytes | Patch series | Restoration failed | Mutated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `local` | 337 | 325 | 12 | 631 | 325 | 5,627,509 | 85 | 3 | 0 |
| `github_clone` | 12 | 11 | 1 | 346 | 90 | 1,547,483 | 9 | 1 | 0 |

One `github_clone` run (`project-brain-control-plane`, 620 branches, timed out
at 300 s) has `fingerprint_unverified: 1` because its `rev-parse HEAD`
fingerprint timed out on one side; its symbolic HEAD and full ref set were
unchanged. The source mutation count is zero across both corpora.

## Failure taxonomy (closed, not hidden)

Every failed analysis is retained in the corpus and classified:

| Failure class | Count | Meaning |
| --- | ---: | --- |
| `missing_git_object` | 6 | `git cat-file` could not read an object (incomplete or partial object store) |
| `missing_tree_or_object` | 4 | `git ls-tree` could not read a tree |
| `analysis_timeout` | 2 | Analysis exceeded its configured timeout |
| `worktree_backlink_mismatch` | 1 | Linked-worktree backlink did not resolve to the repository's own admin directory |

The 13 failed analyses are 10 local repositories with incomplete object stores,
1 local linked worktree with a mismatched backlink, 1 local 814-branch analysis
timeout, and 1 GitHub-clone 620-branch analysis timeout.

## Restoration outcomes

| Restoration class | Count |
| --- | ---: |
| `skipped_below_branch_threshold` | 206 |
| `patch_series_produced` | 94 |
| `stage_exited_zero_artifacts_not_retained` | 32 |
| `not_attempted` | 13 |
| `sandbox_clone_failed` | 3 |
| `binary_or_unreadable_blob_diff_failed` | 1 |

`patch_series_produced` counts restoration runs that completed in a disposable
clone and retained a manifest plus one or more patch files. The 32
`stage_exited_zero_artifacts_not_retained` records are earlier sweeps whose
restoration stage exited zero but whose scratch run directory no longer carries
a manifest; they are deliberately not counted as produced patch series.

## Failed-closed limits observed on real repositories

* Partial or broken object stores (`git cat-file` / `ls-tree` exit 128).
* A linked worktree whose backlink did not match; the analysis refuses to guess.
* An 814-branch repository that exceeded the 240 s local analysis timeout, and
  a 620-branch clone that exceeded the 300 s timeout.
* A partial-clone restoration trial whose disposable clone could not fetch
  missing objects (`sandbox_clone_failed`).
* Restoration diffing a binary/LFS PDF blob failed in the disposable clone
  (`binary_or_unreadable_blob_diff_failed`); the evidence bundle and exhibit
  were still produced.

These are repository and Git-object-store conditions, not GitHub dependencies.

## Branch-count distribution (successful analyses)

| Branches | Repositories |
| --- | ---: |
| 1 | 238 |
| 2-4 | 79 |
| 5-9 | 8 |
| 10-24 | 6 |
| 25-49 | 1 |
| 50-99 | 2 |
| 100-199 | 2 |
| 200+ | 0 |

## Selected case studies

`docs/validation/case_studies.json` selects eight deterministic cases: the
largest restored repository per corpus plus one example of every honest edge.
Repository paths and remote identities are redacted; subjects are identified by
corpus and ref-signature prefix.

| Case | Category | Corpus | Branches | Outcome |
| --- | --- | --- | ---: | --- |
| CS-01 | `multi_branch_restored` | `github_clone` | 110 | Analysis succeeded; 28-patch candidate series produced in a disposable clone |
| CS-02 | `multi_branch_restored` | `local` | 73 | Analysis succeeded; 55-patch candidate series produced in a disposable clone |
| CS-03 | `single_branch_noop` | `github_clone` | 1 | Analysis succeeded; restoration skipped below branch threshold |
| CS-04 | `incomplete_git_object_store` | `local` | 2 | Failed closed: `missing_git_object`; restoration not attempted |
| CS-05 | `worktree_backlink_mismatch` | `local` | 814 | Failed closed: `worktree_backlink_mismatch`; restoration not attempted |
| CS-06 | `analysis_timeout` | `local` | 814 | Failed closed: `analysis_timeout`; restoration not attempted |
| CS-07 | `sandbox_clone_failure` | `local` | 3 | Analysis succeeded; restoration failed closed: `sandbox_clone_failed` |
| CS-08 | `binary_blob_restoration_failure` | `github_clone` | 145 | Analysis succeeded; restoration failed closed: `binary_or_unreadable_blob_diff_failed` |

## Integrity checks

All four generated checks pass:

* `analysis_success_implies_exhibit_bytes` — every successful analysis has a
  non-empty offline exhibit.
* `no_source_repository_mutated` — no record reports a mutated source.
* `unique_record_ids` — record identifiers are unique within the corpus.
* `patch_series_has_patch_files` — every retained "produced" patch series has at
  least one `.patch` file.

The report is read-only over its inputs and uses only the Python standard
library. Full evidence is in `docs/QUALIFICATION_REPORT.md` and
`docs/validation/qualification_summary.json`; this file summarizes it and must
be updated from the generated summary rather than hand-edited independently.

## Boundaries

* No public push and no DEV submission were performed or authorized here.
* The console remains local-only (`127.0.0.1`), standard-library only, and does
  not merge, delete or rewrite source code.
* Failure counts and unverified fingerprints are part of the evidence; broken
  or incomplete repositories are reported explicitly rather than skipped.
