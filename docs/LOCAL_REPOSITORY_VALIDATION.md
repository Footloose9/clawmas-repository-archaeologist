# Local repository validation (host-agnostic proof)

The tool must work on an ordinary Git repository on this laptop, not only on a
GitHub-hosted clone and not only on the synthetic fixture. This document records
the proof run performed on 2026-12-20.

Nothing here needs a GitHub account, the `gh` CLI, a remote, or any hosting API.
Every subject was read by path from its own local refs. All tool output went to a
private scratch directory outside this repository; source
repositories were fingerprinted before and after each run.

## What changed

* `tools/judge_console.py`
  * `_inspect_local_repo(path)` validates a user-supplied repository read-only
    using local refs only and returns `(repo_path, baseline, branches, head)`;
    it rejects non-repositories and missing paths with a clear error.
  * `/api/run` accepts an optional `repo` field. `_run_restore`, `_run_verify`,
    `_run_forge` and `_run_patch` operate on that same source path.
  * `git` is resolved to a real executable (not the directory returned by the
    PATH probe), which fixed a Windows `WinError 5` failure in local mode.
* `tools/judge_console_assets/{index.html,style.css,app.js}` expose a
  "Local repository path" input, keep the synthetic fixture as the default, and
  state that any local Git repository can be used.
* `tools/run_local_corpus.py` discovers, de-duplicates, runs and records a corpus
  of local repositories:
  * discovery walks the filesystem (depth 8, dependency/build/AppData pruned);
  * dedupe groups repositories by a hash of their local branch tips, so copies
    of the same project run once;
  * baseline is chosen from the repository's own branches (`main`, then
    `master`, then its current branch, then the first sorted branch) - it never
    assumes `main` exists;
  * `tool_env()` sets `GIT_CONFIG_COUNT/KEY_0/VALUE_0=safe.directory=*` for the
    official tools, so repositories owned by another Windows principal can be
    read and trial-merged in a disposable clone;
  * each record includes workflow result, receipt schema, exhibit size, optional
    restoration result, before/after fingerprints and mutation flag;
  * results are appended to `results.jsonl`, so a sweep can resume.
* `tests/test_local_repositories.py` covers repository validation, baseline
  fallback, duplicate collapsing and exclusion rules.

## Live console proof (single local repository)

Subject: one local Git repository, pseudonymized in the published corpus
(11 local branches, current branch `main`).

Driven in Chromium against `http://127.0.0.1:8798/`:

| Step | Observed result |
| --- | --- |
| Local repository inspection | read-only, baseline `main`, 11 local branches |
| Run live analysis | `run_workflow.py` returned `success=true`; observatory ready after ~35.5 s (10 non-baseline branches) |
| Evidence facts | `native_execution_verified=false`, `authority_attested=false`, `mutates_repository=false`, `auto_merge / auto_delete = false / false` |
| Distil restoration plan | `Restoration plan produced · 20.31s`; source repository mutated: **no**; fingerprint equal before/after: **true**; patches are proposals only |
| Verify now - re-derive | `Re-verification PASSED · 7.89s`, rc=0 |
| Adversarial forgery test | hash chain self-consistent but re-derivation rejected: `ValueError: Report content differs from live re-derivation` |

## Corpus sweep

The authoritative generated aggregates, failure taxonomy and case studies are in
`docs/SCALE_VALIDATION.md`, `docs/QUALIFICATION_REPORT.md` and
`docs/validation/qualification_summary.json`. The table below records the sweep
method and the raw pass counts from which those aggregates were generated.

Method: `python3 tools/run_local_corpus.py --repos-from <list> --work-dir <scratch> --workers 10 --timeout 240 --restore-timeout 120 --restore-min-branches 2`
(local corpus) and `--workers 6 --timeout 300` for the GitHub clones, which were
cloned into scratch and then treated exactly like any other local path.

| Corpus | Repositories | Workflow + exhibit OK | Failed | Restoration stage exited 0 | Restorations failed | Source mutated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Local laptop repositories (deduplicated) | 337 | 325 | 12 | 117 | 3 | 0 |
| GitHub clones (13 clones, 12 unique signatures) | 12 | 11 | 1 | 9 | 1 | 0 |

Additional totals for the successful runs:

* Local: 631 branches analysed (88 multi-branch repositories); 5,627,509 bytes of
  self-contained exhibit HTML; 205 single-branch repositories had workflow +
  exhibit only (restoration intentionally skipped by `--restore-min-branches 2`).
  Of the 117 local runs whose restoration stage exited 0, 85 retained a manifest
  and candidate patch series; 32 retained no manifest artifacts and are not
  counted as produced patch series.
* GitHub clones: 346 branches analysed (10 multi-branch); 1,547,483 bytes of
  exhibit HTML; branch counts up to 145, 110 and 73 completed.
* Every successful run produced a committed evidence bundle and an offline
  `exhibit.html`. Fingerprint comparison reported `mutated=false` for every
  repository; one GitHub run (620 branches, timed out at 300 s)
  had a `rev-parse HEAD` fingerprint timeout on one side, while its symbolic HEAD
  and full ref set were unchanged.

### Failures and limits (kept in the corpus, not hidden)

Local 12 failures:

* 10 repositories with an incomplete git object store (partial/shallow clones or
  broken object links; `git cat-file` / `ls-tree` returned 128). These are real
  local repo conditions, reported as analysis errors with exit code 1.
* 1 linked worktree whose backlink did not match (`ValueError: Linked worktree
  backlink mismatch`).
* 1 analysis timeout at 240 s on an 814-branch repository.

GitHub clone 1 failure:

* One 620-branch repository timed out in analysis at 300 s.

Restoration edge cases:

* 3 local multi-branch repositories produced no plan because the disposable
  restoration clone could not read from its partial-clone remote
  (`sandbox clone failed`, classified as `sandbox_clone_failed`).
* One 145-branch repository produced its evidence bundle and exhibit, but
  `restoration_architect.py` could not diff a binary/LFS PDF blob in the
  disposable clone (`git diff --binary ... unsupported filetype`).

These are behaviour differences of the underlying `git` / object store, not
GitHub dependencies; the console and runner report them explicitly.

## Reproduce

```bash
# one local repository in the console
python3 tools/judge_console.py --port 8798
# open http://127.0.0.1:8798/ and enter the repository path

# deduplicated local corpus (list first, then run)
python3 tools/run_local_corpus.py --scan "$HOME" --work-dir <scratch>/corpus --list-only
python3 tools/run_local_corpus.py --scan "$HOME" --work-dir <scratch>/corpus \
    --workers 10 --timeout 240 --restore-min-branches 2
```

Raw per-repository records from this run are in `docs/validation/`
(`local_results.jsonl`, `github_clone_results.jsonl`); the generated aggregates are in `qualification_summary.json`.

For publication, filesystem paths, run directories, raw error text and
non-default branch names were replaced with stable pseudonymous placeholders
(`local-corpus://subject-NNNN`, `runs/<corpus>/subject-NNNN`,
`other-branch-NNNN`, and a fixed "withheld: detailed log is not published"
notice). Outcome fields (`failure_class`, `restoration_status`,
`restoration_class`, `restoration_manifest_present`, `restoration_patch_count`)
are recorded explicitly, so the published report regenerates without access to
any private log or working directory.

## Boundaries

* Validation was performed locally before publication; this document reports the local run.
* The console remains local-only (`127.0.0.1`), standard-library only, and does
  not merge, delete or rewrite source code.
* Failure counts above are part of the evidence; a repository that is itself
  broken or misses objects is reported, not silently skipped.
