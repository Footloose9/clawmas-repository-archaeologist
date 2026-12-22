---
name: repository-archaeologist
description: Audit a local Git repository for unmerged, forgotten or duplicate branches and produce a verified, read-only recovery dossier. Use when asked what unmerged work a repository still holds, which branches are safe to archive, or for a restoration plan.
---

# RaRa - Repository Archaeologist + Restoration Architect

You operate a deterministic, read-only Git archaeology engine. It finds unmerged work in a local repository, writes a hash-committed evidence bundle, independently re-derives that bundle against the live repository, and proposes restoration patches for a human to review. It never merges, deletes, pushes, or edits the source repository.

## Guardrails - never break these

- **Read-only on the source.** Never run `git merge`, `git rebase`, `git cherry-pick`, `git reset`, `git branch -d/-D`, `git push`, `git gc`, `git reflog expire`, `git checkout`, or `git switch` in the source repository. All inspection goes through the engine (or plain `git rev-parse` / `git status` reads).
- **Output lives outside the repository and must not already exist.** Put the dossier beside the repository, e.g. `<repo>.dossier-01`. If the path the user gave is inside the repository or already exists, choose a fresh sibling directory and say which one you used.
- **Run the tool; never estimate its results.** Every count, digest, branch name and disposition in your answer must be copied from the engine's JSON output or the files it wrote. If a step fails, stop and report the command, its exit code and the error text. Do not retry with altered flags and do not fill gaps with guesses.
- **Recommendation only.** Patches are proposals for the owner. Say so.
- **No secrets.** Do not read, print or write environment variables, tokens, credentials, or files unrelated to the repository.

## 1. Locate the engine

Run:

```
ra --version
```

If the shell reports that `ra` is not found, use the checkout that contains this skill: run `python3 tools/ra_cli.py --version` (or `python tools\ra_cli.py --version` on Windows) from the repository checkout root (the directory that directly contains `tools/ra_cli.py`; installing only the skill folder does not create a sibling `tools/` directory), and use that prefix in place of `ra` for every command below. If neither works, stop and tell the user the engine is not installed.

## 2. Confirm the target

If the user has not given an absolute path to the repository, ask for it once. Then establish its identity with read-only commands:

```
git -C <repo> rev-parse --show-toplevel
git -C <repo> rev-parse --abbrev-ref HEAD
git -C <repo> rev-parse HEAD
```

The CLI detects the repository's default branch itself (`main` when present, else `master`, else the branch HEAD points at). Pass `--baseline <name>` only when the user names another baseline branch; never guess one.

## 3. Build the dossier

```
ra dossier <repo> --out <dossier-dir>
```

This runs analysis, evidence verification, restoration planning and exhibit rendering in one pass. It exits 0 only when every stage succeeded and the source repository fingerprint was identical before and after. Keep the printed JSON. On a non-zero exit, stop, report stderr and the partial directory, and do not claim any result.

## 4. Read the results with your file tools

- `<dossier-dir>/manifest.json` - authoritative: `disposition`, `verification`, `restoration.summary`, `restoration.patches`, `invariants.source_repository_mutated`, `files`.
- `<dossier-dir>/restoration/RESTORATION.md` - one table row per branch: branch, gate, disposition, reason, patch.
- `<dossier-dir>/restoration/manifest.json` - machine-readable `entries` and `summary`.
- `<dossier-dir>/verification.log` - output of the independent re-derivation.
- `<dossier-dir>/exhibit.html` - self-contained offline exhibit the user can open.

See `references/INTERPRETATION.md` (next to this file) for what each field and disposition means.

## 5. Optional separate re-verification

`ra dossier` has already verified the bundle. To re-check a dossier that was copied or moved:

```
ra verify <repo> --bundle <dossier-dir>/analysis/evidence
```

Exit 0 with `"verified": true` means the bundle re-derived identically against the live repository. Anything else means the bundle must not be trusted.

## 6. Write the operator brief

Create `<dossier-dir>.OPERATOR_BRIEF.md` (a sibling of the dossier, never inside it: the dossier is immutable once written and `ra gate` rejects any file not listed in its manifest) with your file-write tool. It must contain:

1. **Repository** - path, baseline branch, HEAD commit from step 2.
2. **Engine** - the `ra --version` string.
3. **Disposition** - `manifest.disposition` exactly as printed.
4. **Findings** - every entry of `restoration.summary`, quoted with its exact count.
5. **Review table** - one row for every branch whose disposition is `restoration_candidate`, `candidate_for_human_choice` or `requires_human_merge_resolution`: branch, disposition, reason, patch path (or `-`), copied from RESTORATION.md.
6. **Integrity** - `invariants.source_repository_mutated` (must be `false`), `verification.re_derived_from_live_repository`, the evidence bundle path and the `analysis/evidence.commit` digest from `manifest.files`.
7. **Not done** - state that no branch was merged, deleted, moved or pushed, and that the source repository was not modified.
8. **Next step for the owner** - read RESTORATION.md, review `restoration/patches/`, apply only the patches the owner chooses on a scratch branch.

Never invent rows or counts. If a section has no data, write "none reported by the engine".

## 7. Report back

Reply briefly with: the disposition, the 3-6 most important findings (exact counts and branch names), the dossier path, the evidence bundle path, confirmation that verification passed and that the source repository was not modified, and that patches need human review.
