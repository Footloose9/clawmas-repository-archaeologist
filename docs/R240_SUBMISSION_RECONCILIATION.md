# R240 Submission Reconciliation

Status: 2026-12-23. This is the current reconciliation record for the Workshop Wonders submission. It deliberately distinguishes the live DEV post, the current public repository, and older review/status artifacts.

## Current state

- Live DEV post: `https://dev.to/footloose9/repository-archaeologist-recover-forgotten-git-history-without-letting-an-agent-delete-it-4i58` (200, correct title and body).
- Live post snapshot as last read: says **183 tests** and **current public tip `69048f2`**. This is stale relative to the public repository.
- Current code/CI record: **`9256bb6a1c4e519004e0a16b2760dfada6f6841a`**, adding inert Markdown rendering for untrusted restoration evidence names to `88fc71568f3489c6a2e292d48270de3a0e5a9e37` (code `b514f237ca0fabc6d200c55c29b82cf8ba901f6a` plus CI-only fixture identity fix).
- Full suite on the current code tree: **208 tests, OK, 3 skipped, RC=0** (`full_suite_markdown_fix_20261223.log`, 1022.130 s). The earlier release-2 run on `88fc715` was 206 tests in 1482.805 s; the fixture test also passes with no global Git identity (`GIT_CONFIG_GLOBAL` empty; `GIT_CONFIG_NOSYSTEM=1`).
- CI on `9256bb6`: run **51231793941** (`Archaeology reproducibility`) **success**. On `88fc715`: run **51220800542** (`Archaeology reproducibility`) and run **51220801575** (`Validate repository profile`) both **success**. The previous run on `b514f23` (`51200053959`) failed only on the CI-only fixture commit identity.
- Conformance profile and `PUBLICATION_STATUS.md` now point to `9256bb6` for the reviewed/current record.
- Demo video: 4:57, 44,290,088 bytes, sha256 `c9cf61879fab44e896d441490efc923302442aa90242cb0694f89e9029f6febb`, hosted on Pages. It was recorded at `69048f2`; it predates the later dossier-exhibit re-render gate. The gate is in current code/tests, but the video is not claimed to show it.
- Upstream evidence: post-fix mcporter snapshot `9c7d15d588eba9d87eb010b146053d7e9294fd17` gives 19 local branches, 18 candidate entries, 19 patch files (18 candidates plus integration), 649,227 bytes, largest 257,192, verify 0 / gate 0, `source_mutated: false`. The earlier post-fix `49bed84` snapshot gave 21 patch files / 20 candidates / 878,125 bytes. The pre-fix `0ece542` snapshot gave 21 / 20 / 302,380,587 bytes. OpenShell `cc422a58be8d32c3909c9ac1679cb73506bd102e` gives 531 branches, 530 analysed, 525 patch series, 1,203,198 paths, 1,291.15 s, exhibit 91,297,694 bytes. A fresh clone (`84d1a43`) gives 536 branches / 535 analysis entries and an 18,446-group / ~704 MB report; it is the current upstream tip but was not the video's run.

## Markdown rendering hardening (2026-12-23)

Adversarial follow-up found that `tools/restoration_architect.py` and `tools/patch_series.py` interpolated untrusted branch names, conflict labels, and reason text directly into Markdown reports. A repository with a hostile branch name could inject raw HTML into the generated restoration brief or dossier when rendered by an HTML-enabled Markdown consumer. The fix escapes display text and wraps evidence names in delimiter-safe inline code spans; patch bytes, classification, and trial-merge decisions are unchanged. Unit tests cover both renderers, a `markdown-it` (`html: true`) rendering check confirmed no live tags survive, the full 208-test suite passed locally, and CI run `51231793941` passed on code `9256bb6`. The live DEV post still needs the safe edit below.

## Stale or superseded records

- `R236_SUBMISSION_STATUS.md` cites public `main` `ef830d7`, 144 tests, and claims a completed post/survey. It is older than the live post and the current tree.
- `R237_ADVERSARIAL_REVIEW_4/live_post_text.txt` and related entries cite `ef830d7` / 144 tests; the live page is authoritative.
- `R237_ADVERSARIAL_REVIEW_4/ADVERSARIAL_REVIEW_R4.md` cites public tip `e5aa200` / 144 tests. Its structural review is still useful, but its status facts are superseded.
- `R238` board cites `63247da` / 147 tests and an old CI run. It is a board snapshot, not current state.
- `R239_HARDENING_20261222/suite_final_8fa4ce0.log` is the v1.0.0-era run (147 collected, 144/3/0, 485.98 s), not the current 206-test run.
- `R239_HARDENING_20261222/public_runs/mcporter_dossier/restoration/manifest.json` is an empty materialization (`entries: []`, `branch_count 0`). Use `mcporter_materialized_dossier` or re-run; do not cite the empty one.
- `07_IMPLEMENTATION/submission_drafts/DEV_POST_FINAL_R238.md` is a **144 / `e5aa200`** draft, not the live **183 / `69048f2`** page; do not publish it as-is. The live page is authoritative, and the safe live edit is the five-point patch in this document.
- `docs/REPUBLICATION_INVENTORY.md` and `docs/PUBLIC_RELEASE_INVENTORY.md` are pre-release snapshots with older trees and counts.

## Recommended post edit (safe, non-disruptive)

1. Replace **183** with **208** in the two current statements (reproducibility setup and judges' fast path).
2. Replace current public tip **`69048f2`** with **`9256bb6`**, noting the rendering hardening on top of `88fc715`.
3. Add one sentence: “The 4:57 video was recorded at `69048f2`; it predates the later dossier-exhibit re-render gate, which is covered by current code and tests but is not claimed in the video.”
4. Link `docs/UPSTREAM_EVIDENCE.md` from the reproducibility section so the 21/20/878,125 and 18/18/649,227 snapshots are traceable.
5. Keep the video URL, hash, chapters, Agent Session disclosure, and the explicit no-native-execution/no-authority-attestation language unchanged.

Do not add a native-execution or authority-attestation claim, and do not change the one-entry/track structure.

## Estate notes

- `r170` is a 13k-deletion rewrite branch; do not merge it. It is not additive and would disturb the public record.
- `R239/judge_clean` is a tag/v1.0.0 clean-copy review tree; it is useful for reproducibility but is not the current tip.
- `Footloose9/agent-conformance-lab` contains a workflow document pinning `69048f2`. If that repo is used as the workflow reference, update the pinned head to `88fc715` or note that it is a snapshot at the date written.
- Private repositories (`project-brain-control-plane`, `ghost-of-guy-fawkes`, `openclaw-conformance-lab-prepublic-archive`, `hyperfabric-exchange`, `soho-brain`) are not to be touched for this public submission without explicit approval.

## Verification

Re-verify after any edit: HTTP 200, title, body length, absence of the stale `183` / `69048f2` text, presence of the current tip and 208 count, link statuses, and the live MP4 HTTP 200 / content-length / ETag.