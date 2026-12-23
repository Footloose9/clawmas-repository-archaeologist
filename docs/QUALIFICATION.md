# Qualification evidence: OpenShell-native archaeology prototype

**Status:** historical R209 qualification evidence, preserved as written at the time. References below to a pending DEV post, public push, or survey response describe the R209 record; see [R240_SUBMISSION_RECONCILIATION.md](R240_SUBMISSION_RECONCILIATION.md) for current publication status. Current version, test count, and verification scope are documented in [README.md](../README.md); this page is an incremental engineering log, not a description of the `v1.0.0` release.

## Scope

- Competition: DEV OpenClaw Round 2, *Workshop Wonders* main track and optional *North Pole Security* sponsor track.
- Runtime: NVIDIA OpenShell with a synthetic Git fixture.
- Fixture: synthetic branches only; no third-party or private repository content.

## Current cloud-controlled qualification (R209)

A cloud model using `openai/gpt-5.6-luna` controlled an existing OpenShell sandbox without copying credentials or changing the sandbox policy. OpenClaw `exec` invoked the source-bound archaeology runner; OpenClaw `read` inspected the resulting report; the agent returned a final response.

The fresh, non-overwriting `R209_AGENT_EVIDENCE` bundle completed with runner exit 0 and independent verifier exit 0. The three classifications were `dual-budget`, `phase-observability`, and `timeout-budget`, each `distinct_from_baseline` and requiring manual review.

- Report SHA-256: `da35788cf1d7990f49ed76920ce3e0a614bdac2063e74625c96c1b741d798e36`.
- Receipt SHA-256: `455a93db99d6e974fa3df0772a7b6e28835a6374d24731020ac1664b47407388`.
- Commit/marker SHA-256: `3d3e2e508920e8546696bb21ba64ed94a3cec88402f51e5666e4052bec6fd9aa`.
- Marker and commit bytes match; report, receipt, and commit metadata agree; source context was preserved.
- Recorded full regression: **67 passed, 3 Linux-only skips**.
- Current targeted adversarial/regression check: **52 passed, 3 Linux-only skips, 0 failures**.

The report digest matches an older deterministic checkpoint, but that does not substitute for R209: the fresh bundle identity, cloud OpenClaw tool trace, verifier, and delivered response are the evidence of the new run.

## Positive execution evidence

Earlier native OpenShell work transferred and analyzed only a synthetic fixture. The host and sandbox reports were compared independently; canonical branch, commit, ancestry, file-status, Git-blob, and SHA-256 evidence matched after excluding expected absolute-path differences. The public CI qualification also passed fixture generation, census generation, and JSON validation.

The offline exhibit verifies the committed evidence bundle before rendering. It does not merge, delete, rewrite refs, or modify the examined repository.

## Network-boundary witness

The companion witness performs only two metadata GET requests and discards both response bodies. A native OpenShell run returned:

```json
{
  "allowed": {"path": "/v1/models", "http_status": 200, "body_discarded": true},
  "denied": {"path": "/api/tags", "http_status": 403, "body_discarded": true},
  "expected_allow": true,
  "expected_deny": true
}
```

An independent host-local comparison returned HTTP 200 for `/api/tags`. This is consistent with path-scoped network policy and is safe metadata-only behavior. A private supervisor-log probe now attributes the sandbox denial to the OpenShell L7 policy. The sponsor demonstration must preserve a sanitized native excerpt and correlate it to the same recorded workflow; this does not establish filesystem isolation.

## Evidence boundaries and remaining gates

- R209 proves a completed cloud-controlled OpenClaw allowed workflow and independently verified evidence.
- The archaeology receipt records `native_execution_verified=false` and `authority_attested=false`; it does not itself attest protected authority.
- The network witness proves observed allow/deny behavior for one local metadata boundary only. It proves no general filesystem boundary or credential isolation.
- A short screen recording must show actual software, OpenClaw participation, OpenShell in action, independent verification, and repository preservation.
- At R209 the official DEV post, sanitized public release, and NVIDIA feedback survey were pending (see R240 for current status). The survey is required for North Pole Security award eligibility.

## Reproduction

```bash
python tools/generate_judge_ground_truth.py --repo /path/to/demo/source
python tools/recoverable_run.py --repo /path/to/demo/source --bundle /path/to/demo/evidence
python tools/recoverable_run.py --repo /path/to/demo/source --bundle /path/to/demo/evidence --verify
python tools/render_evidence_brief.py --repo /path/to/demo/source --bundle /path/to/demo/evidence --out /path/to/demo/exhibit.html
python -m unittest discover -s tests -v
```

Use NVIDIA's supported OpenShell CLI to upload only a synthetic fixture and invoke the script inside a restricted sandbox. Do not broadly enable network egress, disable sandbox policy, or publish credentials.

Official challenge: https://dev.to/challenges/openclaw-2026-12-16
## R222–R224 status

- Hardened wrapper (`tools/run_workflow.py`, sha256 `5d83c6490fa6e68ee77b2517aafd40bf5a54325dd608a0aa19a4325b79a6d121` at R222; superseded by R225 edits, current digest recorded below)
  preserves partial evidence on launch error/interrupt, binds artifact digests, fails cleanly on no-clobber and
  missing-repo, and points the summary at the committed `evidence.commit` root. Targeted tests 7/7.
- The hardened workflow ran end to end inside OpenShell sandbox `assistantwin` on durable fixture
  `r223-fixture` (base `e654248ff17c6a36d03bcf359b477e640bdc0df6`): success, four steps exit 0,
  `evidence.commit` sha256 `dc9bb31e5554b9bf481e6e3baba3eef51a85861881c5f213943d2fb0bd2b7ee0`,
  exhibit sha256 `cc6d746a054b9bcefd05b0dbb2f9db5300af632a2c0c9d836f380a7566ba8118`,
  independent verify exit 0 with `pre_execution_context_matched: true`.
- Full suite on Linux: 75 passed, 0 failed, 0 skipped (3 subtests). The 3 Linux-only tests that skip on Windows
  execute and pass here.
- Agent integration: embedded local and gateway runs produced clean turns but no tool call; the only genuine
  native OpenClaw `exec` invocation remains R205 session `e69056d8-8140-4fc9-801d-e0afc303c5bf` event 8.
  A genuine agent-directed loop is not claimed.
- Receipt defaults remain `native_execution_verified=false` and `authority_attested=false`. At R209, video, public push,
  and submission were pending and required explicit owner approval (see R240 for current status).

## R225 adversarial verification and live judge console

- `recoverable_run.py` (`sha256 69345388d5fd2afe8345dac409861c038fdcc407590fe171bcb5f47147d88311`) now re-derives the report during
  verification (`verify_bundle(..., rederive=True)`; `--verify` enables it). A bundle whose report was altered and
  whose report -> receipt -> commit digest chain was recomputed to match is rejected with
  `Report content differs from live re-derivation`, even though the chain itself validates.
  `execution_receipt.py` (`sha256 9930e14dc7a004b94c5a42cd8a682d38705b8b3c5c4afdc2a59415ff41b0fc81`) exposes `verify_persisted_receipt` for the
  chain check.
- `tests/test_rederivation.py` adds two adversarial tests (self-consistent forgery rejected; post-commit repository
  change rejected). Full Linux suite at R225: **77 passed, 0 failed, 0 skipped** (R226 below records the current 83-test suite).
- `tools/judge_console.py` (`sha256 b83f93aac298537b8fc26699c1aaf983b9bcf7d63f8f6d87ca4ab71ee0e5bd8c`; superseded by R226 below) and `tools/judge_console_assets/`
  (`index.html 0d45b44695cd6f4180ffad0a27b4d858f02357b8036ccab895a089a811ac5604`, `app.js 86f2cebaab12c64aa2197da27fbbcf676d400ceffde132f3ba2ac3d6cbbdd2c5`,
  `style.css 2be87040e7c45f3204eaa6c73e7f002a4f1f894a46499c9673be2911ef486e25`) provide a stdlib-only, loopback-only live presentation
  console (`python tools/judge_console.py --open`). It invokes only the official scripts in a private temporary
  directory, never mutates the repository or evidence, and demonstrates the forgery rejection interactively.
  Smoke-verified live: 11 streamed events, steps 0-4, workflow success `true`, evidence valid `true`, exhibit HTTP
  200, verify exit 0, forgery verdict `REJECTED` (`chain_self_consistent: true`, `rederived_ok: false`).
- Receipt defaults remain `native_execution_verified=false` and `authority_attested=false`. No agent-directed
  OpenClaw `exec` loop is claimed. At R209, public push and submission were pending explicit owner approval (see R240 for current status).

## R226 Restoration Architect (the Yang) and live-plan console

The archaeology stage is complemented by a separate restoration stage that turns each verified fossil into an actionable, evidence-backed disposition.

- New `tools/restoration_architect.py` (`sha256 9f935aa6310d49c2094518b1dbbb05989e68d8eba0eb2150d38f511ed37eb6f3`),
  schema `clawmas.archaeologist.restoration.v1`. It refuses to run unless `verify_bundle(..., rederive=True)`
  re-verifies the committed bundle against the live repository, and refuses an `--output` inside the source
  repository. Every trial merge/cherry-pick/apply happens in a disposable clone under a private temp directory;
  source HEAD/refs are SHA-256 fingerprinted before and after (`source_repository_mutated: false`, fingerprint
  unchanged). It emits `manifest.json`, `RESTORATION.md` and `patches/`, including a per-branch patch for each
  candidate and a cumulative `restoration-integration.patch` that is proven by resetting the disposable clone to
  baseline, applying it, and matching the resulting tree hash to the trial-integrated tree.
- Dispositions on the ten-branch judge fixture: `restoration_candidate` 2 (`same-path-conflict`, `unique-feature`),
  `candidate_for_human_choice` 2 (`parallel-alt-a`, `parallel-alt-b`; standalone candidates, never auto-chosen),
  `requires_human_merge_resolution` 1 (`diverged-feature`; conflicts `src/core.py`),
  `archive_content_equivalent` 2 (`exact-duplicate`, `exact-relocation`), `archive_no_restoration` 3
  (`ancestor-snapshot`, `history-reverted`, `same-head`). Integration tree
  `cbab41693c4ba03ff9d26e435df369d9a61fbcc5`; changed files `features/search.py`, `src/core.py`; invariant
  `auto_merge_in_source: false`, `auto_delete_in_source: false`, `human_application_required: true`.
- Independent reproduction: applying `patches/restoration-integration.patch` to a fresh clone of baseline
  `01fd4da19e015816a3c760879a1bbb9b4c1e5658` and running `git write-tree` yields the identical tree hash
  `cbab4169…`; `--check "python3 -m compileall -q src features plugins"` exits 0 in the restored clone;
  a forged bundle exits 2 with `Report content differs from live re-derivation`; an `--output` inside the source
  exits 2 with `output must be separate from source`. Scope boundary: patches carry literal branch content and
  are not semantic conflict resolutions; conflicts remain for a human.
- `tests/test_restoration_architect.py` (`sha256 90de716693d327eaa645057e8fe744f229b103c82dfd277bb3eccb3e2ce79663`)
  adds six tests. Full Linux suite: **83 passed, 0 failed, 0 skipped** (WSL Ubuntu, 45.8 s).
- `tools/judge_console.py` (`sha256 577e7282e1a9dcdebb3ebc797c95b30adc7c81f4d4f5d991e5d93ed1a10f684a`) and assets
  (`index.html 4a84efde0ecc3b1f35133b946ca10e557d9a79ed3bc7b17ee506af3edc359d63`,
  `app.js 7dd1643822992a92841288c028b34e1c04de367b07eec054e0125a2202567a7c`,
  `style.css bef25fa912dc3dcd09d54045781cdb8a03e9999cfa07e98994fce443645cb632`) gain a **Distil restoration
  plan** action (`POST /api/restore`) that runs the official architect on the job's own verified bundle and
  renders the disposition table with patch downloads (`GET /api/patch`, filename-validated, confined to the
  job's `restoration/patches/`). Native Windows smoke: run succeeded with 11 streamed events, restore exited 0 in
  12.65 s, summary matched the counts above, integration tree matched, `restoration-integration.patch` served
  (353 bytes), traversal-style patch names refused with 404. Source repository still never mutated.
- `docs/RESTORATION_CONTRACT.md` records the separate contract required by the Open-Source Conformance Declaration for the write-capable companion stage (disposable clone only, refusal states, literal-content scope).
