# Repository Archaeologist: recover forgotten Git history without letting an agent delete it

> **Draft only. Do not publish until the live OpenClaw workflow, demo video, and sponsor evidence are verified.**
>
> **Track:** Workshop Wonders
> **Sponsor track sought:** North Pole Security / NVIDIA OpenShell (only if the recorded deny/allow demonstration qualifies)
> **Tags:** #openclawchallenge

## The problem

Most engineering repositories are not tidy timelines. They contain abandoned branches, alternate implementations, linked worktrees, reverted changes, files that moved without preserving names, and implementations that share names but not contents. A naive diff is not a recovery plan. A matching hash proves equality of bytes, not equality of history or permission to delete a copy.

I built **Repository Archaeologist**, an evidence-first workflow that reads the Git object graph and produces inspectable, replayable decisions. Its default answer is not "merge the branch." Its default answer is "show me the evidence, then justify the action."

## What it does

- Inventories branch history using Git objects and a chosen baseline.
- Separates **tip ancestor of baseline**, **same head**, **baseline ancestor of tip**, **diverged history**, and incomplete history.
- Identifies new content, same-path conflicts, exact bytes under other paths, and content-relocation candidates without claiming intent.
- Preserves file SHA-256 evidence and branch references.
- Writes a separately committed report/receipt evidence bundle outside the examined repository; rejects mismatched content on re-verification.
- Creates a self-contained offline HTML exhibit, with branch decisions and source hashes, only after verifying its committed evidence.
- **Never** automatically merges, prunes, deletes, or rewrites the examined repository.


## The Yang: from fossils to working structure

Finding abandoned history is only half the job. The companion stage — **Restoration Architect** (`tools/restoration_architect.py`) — consumes a verified evidence bundle and distils every branch into a concrete disposition: an executable candidate patch, a human-choice alternative, a merge-conflict packet, or the evidence-backed reason nothing needs restoring. Trial merges run only in a disposable clone; the examined repository is fingerprinted before and after and must be untouched; the cumulative integration patch is proven by reproducing the trial-integrated tree hash from the baseline. Nothing is ever auto-merged, auto-moved, or auto-deleted: archaeology is the Yin that establishes the evidence, restoration is the Yang that turns it into structure for a human to apply. On the ten-branch fixture it handles all ten branches — 2 clean restoration candidates, 2 alternatives for human choice, 1 merge-conflict requirement, 2 already-present content equivalents, 3 requiring no restoration — while carrying the honest boundary that a patch is literal branch content, not an invented semantic conflict resolution.

## Live judge console instead of a video

Instead of asking judges to trust an edited recording, `python tools/judge_console.py --open` serves a zero-install loopback console that runs the official scripts live: analysis and evidence commit, independent re-deriving verification, an in-console self-consistent tamper test that is still rejected, the offline exhibit, and the restoration plan with downloadable patches. Every number on screen comes from the tool run in front of the judge.


## Why not just ask an AI which branches to keep?

Because a language model can infer intent that was never proven. Branch ancestry, exact Git objects, and content fingerprints must be mechanically established before any model explains them. The agent is an operator of a constrained tool, not the source of truth.

## Reproducible demonstration

**Small case (4 branches):** a novel search feature, a same-name conflict, an exact duplicate at a different path, and an alternative implementation. The independently verified offline exhibit includes concrete hashes and review decisions.

**Judge's ground truth (10 branches):** deliberately includes an ancestor already contained in the baseline, a branch pointing to the same commit, divergent development, a same-path conflict, unique content, exact duplicated content, exact-content relocation, a revert that restores the baseline tree but retains distinct history, and two parallel branches with byte-equivalent content. Automated tests compare each actual classification against definitions fixed before analysis.

**Operational-shape case (432 files):** a synthetic large baseline with independent branches representing one timing budget change, two timing changes, and additional phase-observability. The generator reproduces general failure categories without distributing private code.

**Real linked-worktree qualification (private evidence only):** a valid linked Git worktree yielded 23 non-baseline refs: 18 diverged, four baseline ancestors, one same head. Its complete evidence and independently verified receipt remain private; no proprietary file or path needs to appear in this public post.

## NVIDIA OpenShell and the local-agent boundary

The deterministic archaeology engine and offline evidence renderer have executed within an NVIDIA OpenShell sandbox while keeping the examined repository read-only. In R209, a cloud-backed OpenClaw agent using `openai/gpt-5.6-luna` issued the allowed `exec` and `read` actions, produced a fresh committed bundle, passed independent verification, and delivered a final response. The evidence receipt still records `native_execution_verified=false` and `authority_attested=false`, so the submission must not describe the receipt as protected supervisor attestation.

For the sponsor track, show (1) an actual allowed read-only archaeology tool call through OpenClaw, (2) a separately observed denied operation outside the approved filesystem/network boundary, and (3) independently verified evidence output. Do not claim that a historical denial from a different test run proves the final workflow's enforcement.

## Engineering checks

Recorded qualification includes a full R209 regression of 67 passed with 3 Linux-only skips. A targeted adversarial/regression run covering ancestry, object identity, evidence publication, receipts, tamper rejection, and exhibit rendering passed 52 tests with 3 Linux-only skips. At the R227 hardening increment, the final full suite is 206 tests, OK, 3 skipped, RC=0 at b514f23; the 67/52 figures remain historical. The final public release should rerun the documented full suite at the release commit and retain its environment and result receipt.

The evidence receipt separates four ideas often conflated by AI demonstrations: **a report exists**, **its bytes match the committed digest**, **its source checkout remains the same**, and **an autonomous agent executed it**. The first three can be demonstrated deterministically. The fourth requires its own tool invocation record.

## Video storyboard (90-120 seconds, to record with real screen capture)

1. **Problem, 0-15s:** show synthetic branches. "Same name is not same code. Same bytes are not the same history."
2. **Live operation, 15-35s:** show the real R209-style OpenClaw agent invoking the allowed Git archaeology command through OpenShell, then show the fresh bundle and independent verifier. Use only a real screen recording; do not recreate traces in editing.
3. **Ground truth, 35-65s:** open the ten-branch exhibit. Expand *ancestor-snapshot*, *diverged-feature*, *exact-relocation*, and *history-reverted*; compare their different review gates.
4. **Integrity, 65-85s:** show the committed bundle verification and a tampered synthetic report rejected.
5. **Boundary, 85-105s:** demonstrate a harmless blocked action outside approved OpenShell permissions and show native policy/denial evidence from the same recorded qualification. The HTTP witness alone is not sufficient for a North Pole Security claim.
6. **Conclusion, 105-120s:** show no repository changes and summarize what remains human-authorized. Invite judges to reproduce with provided synthetic fixture commands.

## Publication gates

- [x] Cloud-backed OpenClaw tool invocation completes the allowed archaeology action and is independently verified.
- [ ] Exact OpenShell policy and a genuine blocked operation are captured and correlated to the same recorded workflow. A separate metadata-witness supervisor record is available privately.
- [ ] Safe, public synthetic repository and code with passing tests are pushed after authorization.
- [ ] Short screen-recorded video shows real behavior, not simulated agent tool success.
- [ ] DEV post uses the current official challenge template and hashtag.
- [ ] NVIDIA OpenShell feedback survey is completed for sponsor eligibility.
- [ ] No local paths, proprietary datasets, secrets, or private source material appear in published material.


## Hardening and Transparency (R221)

This submission benefits from rigorous adversarial review and documented hardening actions. Key transparency artifacts:

- **Receipt transparency**: `RECEIPT_TRANSPARENCY.md` — acknowledges known `native_execution=null` and `authority_attested=false` as intentional boundary conditions, not defects. Provides causal justification per Sovereign Human Principle.

- **Windows OpenShell control path**: `WINDOWS_CONTROL_PATH.md` — documents the reproducible allow/deny pattern (GET /v1_models 200, GET /api_tags 403) observed via OpenShell egress witness.

- **Timeout contract standardization**: `TIMEOUT_CONTRACT.md` — standardizes the OpenClaw/native OpenShell timeout mapping for reproducible configuration.

- **Evidence timestamp preservation**: `EVIDENCE_TIMESTAMP_FIX.md` — documents the non-overwriting staging path and fsync protocol for timestamp fidelity.

All four documents are newly authored as part of the R221 hardening campaign. They do not modify any existing source code or repository content; they provide causal justification for known attestion gaps and documented friction points.
