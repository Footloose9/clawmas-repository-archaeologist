# Reading a Repository Archaeologist dossier

## manifest.json (top level)

| Field | Meaning |
|---|---|
| `schema` | Result schema identifier. |
| `disposition` | Overall outcome: `success`, `needs_review`, or `failed_closed`. `needs_review` is expected whenever any branch needs human action. |
| `repository` | Absolute `root` audited and the `baseline` branch used. |
| `analysis.success` | Analysis stage completed. |
| `analysis.workflow_sha256`, `analysis.evidence_commit_sha256`, `analysis.exhibit_sha256` | Digests of the workflow record, the evidence commit marker and the rendered exhibit. |
| `verification.re_derived_from_live_repository` | `true` only if the evidence bundle was re-derived from the live repository and matched. |
| `verification.log_sha256` | Digest of `verification.log`. |
| `restoration.summary` | Counts per disposition class across all examined branches. |
| `restoration.patches` | List of proposed patch files with `path`, `sha256`, `bytes`. |
| `restoration.auto_merge`, `restoration.auto_delete` | Always `false`: the engine never applies or removes anything. |
| `invariants.source_repository_mutated` | Must be `false`; it is computed by fingerprinting the repository before and after. |
| `invariants.recommendation_only` | `true`. |
| `files` | Map of every file in the dossier to its sha256 and size. |

## Branch dispositions

| Disposition | Meaning | Owner action |
|---|---|---|
| `restoration_candidate` | The branch holds unique commits that are absent from the baseline. | Review its patch; restore if wanted. |
| `candidate_for_human_choice` | Content-equivalent alternatives exist across branches; the engine cannot prove which one is intended. | Compare the listed candidates and choose or decline. |
| `requires_human_merge_resolution` | Unique commits exist but a trial merge in a disposable clone conflicted with the baseline. | Resolve manually on a scratch branch. |
| `archive_content_equivalent` | The branch content already exists in the baseline (same path or relocated). | Archiving is safe from a content standpoint. |
| `archive_no_restoration` | No recovery is required: the branch is an ancestor of the baseline, shares its head, or its history was already reverted. | Archive. |

## Gates and reasons

`gate` names the decision boundary that produced the disposition; `reason` gives the rule identifiers (for example `unique_commits_absent_from_baseline`, `trial_merge_conflict`, `duplicate_content_already_in_baseline`). Quote them as printed. A single reason field may contain several identifiers separated by `;`.

## Evidence bundle

`analysis/evidence/` holds `.archaeology-bundle-<id>/` with `report.json`, `commit.json` and `receipt.json`, plus the `evidence.commit` marker next to it. The bundle is hash-chained: editing any member makes `ra verify` fail closed with a digest mismatch, and the dossier is then not to be trusted.

## Invariants shown in RESTORATION.md

- Trial merges run only inside a disposable clone that is removed afterwards.
- Nothing is merged, moved, reset or deleted in the source repository.
- Parallel alternatives and content-equivalent duplicates are never collapsed automatically.
