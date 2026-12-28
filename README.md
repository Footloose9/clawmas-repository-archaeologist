# RaRa - Repository Archaeologist + Restoration Architect

**One read-only system, two stages: archaeology then restoration architecture.** RaRa turns a messy local repository into a verified recovery dossier: what is on every branch, what was never merged, what is duplicated, what conflicts, and an explicit disposition with a patch for each branch worth restoring - without changing a single ref in the audited repository.

The **Repository Archaeologist** reads the Git graph and commits the evidence; the **Restoration Architect** consumes that verified evidence and proposes dispositions and patches. They ship as one pipeline and one CLI. `rara` and the original `ra` are the same command; the package name, schema identifiers and OpenClaw skill id `repository-archaeologist` stay stable for compatibility.

Every long-lived repository accumulates branches nobody merged and nobody deleted: abandoned experiments, duplicated worktrees, half-finished features, branches that only exist as names. `git branch` lists them; nothing tells you which ones still hold unique work or whether restoring them will conflict. Repository Archaeologist answers that with evidence you can re-check: it audits the repository, writes a hash-committed evidence bundle, **re-derives the same analysis from the live repository to prove it reproduces**, and writes a self-contained dossier with a restoration plan.

It ships as a CLI (`rara`, also available as `ra`) and as an OpenClaw skill so an agent can run the audit, read the dossier and hand the owner a short, source-bound brief.

## What it does

- Inspects every branch against a baseline (`main` by default) in a **disposable clone** - the source repository is opened read-only and fingerprinted before and after.
- Records, per branch: unique commits, files changed, ahead/behind, duplicate and content-equivalent branches, and the result of a **trial merge** (clean, conflict, or needs a human choice when two branches touch the same path in parallel).
- Builds a hash-committed evidence bundle (`commit.json`, `report.json`, `receipt.json`), then **verifies it by re-deriving it** from the live repository.
- Writes `RESTORATION.md` and one `.patch` per branch that can be restored, plus one integration patch for branches that merge cleanly.
- Renders an offline `exhibit.html` - a single self-contained page that opens with no network, no JavaScript CDN and no server.
- Never merges, deletes, pushes, resets, checks out or garbage-collects anything in the audited repository. The dossier is a recommendation for a human, not an action.

## Quick start

Requirements: Python 3.10+ and `git`. Standard library only, no network access.

```bash
git clone https://github.com/Footloose9/clawmas-repository-archaeologist.git
cd clawmas-repository-archaeologist

# install the `ra` command (pip, uv or pipx all work; the JSON below uses it)
pip install .

# build the ten-history synthetic repository used for judging
python3 tools/generate_judge_ground_truth.py --repo /tmp/archaeology-challenge

# one command -> one dossier
ra dossier /tmp/archaeology-challenge --out /tmp/archaeology-challenge.dossier-01
```

Without installing, the same command is `python3 tools/ra_cli.py dossier ...`. The summary printed to stdout is:

```json
{
  "schema": "repository-archaeologist.dossier.v1",
  "dossier": "/tmp/archaeology-challenge.dossier-01",
  "disposition": "needs_review",
  "patches": 5,
  "restoration_summary": {
    "archive_content_equivalent": 2,
    "archive_no_restoration": 3,
    "candidate_for_human_choice": 2,
    "requires_human_merge_resolution": 1,
    "restoration_candidate": 2
  },
  "source_mutated": false
}
```

Then open `exhibit.html` in a browser, or check the evidence yourself. The bundle is stored in a hidden `analysis/.archaeology-bundle-*` directory; `--bundle` takes its committed name (`analysis/evidence`), which resolves through `analysis/evidence.commit`:

```bash
ra verify /tmp/archaeology-challenge --bundle /tmp/archaeology-challenge.dossier-01/analysis/evidence
ra gate --dossier /tmp/archaeology-challenge.dossier-01
```

## What is in the dossier

| Path | Contents |
|---|---|
| `manifest.json` | Top-level index: disposition, repository identity, analysis and exhibit digests, verification digest, restoration summary, patches, invariants, and a SHA-256 for every other file in the dossier |
| `verification.log` | Output of the re-derivation against the live repository |
| `exhibit.html` | Offline exhibit of the evidence (open directly in a browser) |
| `restoration/RESTORATION.md` | Human-readable restoration plan: one row per branch with disposition, reason and patch |
| `restoration/manifest.json` | Machine-readable plan with branch identities and patch digests |
| `restoration/patches/*.patch` | Proposed patches, including the integration patch for clean merges |
| `analysis/.archaeology-bundle-*/` | The committed evidence bundle (`commit.json`, `report.json`, `receipt.json`), published atomically via the marker next to it |
| `analysis/evidence.commit` | Marker naming the hidden bundle directory and binding it to its baseline commit; `--bundle analysis/evidence` resolves through it |
| `analysis/workflow.json`, `analysis/*.log` | Run metadata for the engine stages |

## Dispositions

Each branch gets one:

| Disposition | Meaning |
|---|---|
| `restoration_candidate` | Unique work that trial-merges cleanly; a patch is proposed |
| `candidate_for_human_choice` | Parallel alternative to another branch (same intent, different work); the owner picks |
| `requires_human_merge_resolution` | Unique work that conflicts on the same path during trial merge |
| `archive_content_equivalent` | Content already present on the baseline; nothing to restore |
| `archive_no_restoration` | Merged or empty; nothing to restore |

The dossier's `disposition` is `success`, `needs_review` or `failed_closed`.

## Proof on real repositories

Two public repositories, cloned unmodified and analysed on a Windows workstation:

| Repository | Branches | Result |
|---|---|---|
| `openclaw/mcporter` | 21 materialised; 20 unmerged analysed against `main` | 21 patch files; 7,064 branch file paths compared; 20 candidates for human choice; `source_mutated: false`; 87.2 s |
| `ai-openshell/openshell` | 531 materialised; 530 analysed against `main` | 525 patch series; 530 dispositions (524 `candidate_for_human_choice`, 6 `archive_no_restoration`); 1,203,198 branch file paths compared; 1,291.15 s restoration stage; 0 mutations |

In both runs the source fingerprint was identical before and after. Every count above comes from the on-disk `restoration/manifest.json`, not from a summary written by hand.

**Fresh-clone re-run (2026-12-22, clean install of 1.0.0).** `openclaw/mcporter` was cloned again from scratch; its `main` was `9c7d15d588eba9d87eb010b146053d7e9294fd17` with 19 local branches materialised from remote refs. `ra dossier` exited 0 in 61.4 s: 19 patch files (18 candidate patches plus an empty integration patch), 18 `candidate_for_human_choice` entries, 649,227 candidate bytes (largest 257,192 bytes), `source_mutated: false`, refs and HEAD identical before and after. `ra verify` exited 0 with `"verified": true`; `ra gate --dossier` exited 0 with `"passed": true`. The counts are lower than the earlier snapshot above because upstream `main` moved between runs. A fresh clone of `ai-openshell/openshell` at `84d1a4390999542bff8172ea05cfe0bbf7fe101a` was also analysed on 2026-12-22 (`ra analyze`, exit 0 in 896.6 s, 535 branches excluding baseline, 18,446 cross-branch equivalence groups, `evidence.valid: true`, refs unchanged); `analyze` is census-only and produced no patch files.

Separately, four private repositories (names withheld) were audited read-only: 75 non-baseline branches, 74 `candidate_for_human_choice` and 1 `archive_no_restoration`, 0 merges or deletions, 0 source mutations. Only aggregate counts are published. Details and SHA-256 digests for the public re-run are in [docs/UPSTREAM_EVIDENCE.md](docs/UPSTREAM_EVIDENCE.md).

A further five-repository operator field trial (2026-12-22), run from a separate working copy, produced 67 findings (22 archive, 38 human choice, 7 restoration candidates) across five gate-passing dossiers with every source repository left unmodified. That trial exposed the structured-fingerprint compatibility defect fixed in `tools/ci_gate.py`; the aggregate record is in [docs/PORTFOLIO_FIELD_TRIALS.md](docs/PORTFOLIO_FIELD_TRIALS.md).

## Use it from OpenClaw

The repository ships an OpenClaw skill in `skills/repository-archaeologist/`. It teaches an OpenClaw agent to run the engine with `exec`, read `manifest.json` and `RESTORATION.md` with `read`, and write an `OPERATOR_BRIEF.md` with `write` that quotes only numbers present in the dossier.

```bash
openclaw skills --agent main install ./skills/repository-archaeologist
openclaw skills --agent main info repository-archaeologist --json
```

A recorded live run on 2026-12-20 (OpenClaw agent `main`, ten-branch synthetic repository): 16 tool calls, 0 failures, 111 s wall time, disposition `needs_review`, 5 patches, `source_mutated: false`, `re_derived_from_live_repository: true`. The agent's only write was `<dossier-dir>.OPERATOR_BRIEF.md` beside the dossier directory (never inside it). Full transcript shape, command and caveats: [docs/OPENCLAW_INTEGRATION.md](docs/OPENCLAW_INTEGRATION.md).

## Command reference

| Command | Purpose |
|---|---|
| `ra dossier REPO --out DIR` | Full pipeline: analyze, verify, plan restoration, copy exhibit, hash everything into `manifest.json` |
| `ra analyze REPO --out DIR` | Census only: per-branch evidence and exhibit, no restoration plan |
| `ra verify REPO --bundle DIR` | Re-derive the evidence bundle at its baseline and check every digest |
| `ra restore REPO --bundle DIR --output DIR` | Build a restoration proposal from verified evidence |
| `ra gate --dossier DIR` | CI gate: check dossier digests and re-derive the evidence; non-zero on drift |
| `ra portfolio --out DIR [--scan DIR]` | Scan local trees for repositories with unmerged branches and rank them |
| `ra series --repo REPO --synthesis FILE --branch B --out DIR` | Validate an ordered patch series in a disposable clone |
| `ra synthesize REPORT --out FILE` | Cluster unrecovered branches into human review groups |
| `ra stress --work-dir DIR` | Build and run the hostile local repository stress corpus |
| `ra report --corpus LABEL=PATH --out-dir DIR` | Deterministic qualification report over result corpora |

Exit codes are stable: `0` success, `2` refused, failed closed, or verification/gate failure (`ra: <message>` on stderr for refused commands; `ra verify` prints a `repository-archaeologist.verify.v1` JSON result with `verified: false`), `3` analysis or restoration completed without full success.

## Guarantees, and what backs them

- **Read-only by construction.** The engine opens the source repository only for `git` reads and fingerprints its Git refs and HEAD before and after (configuration files and unreferenced objects are outside this fingerprint); `ra dossier` refuses to publish if the fingerprints differ. `manifest.json` records `invariants.source_repository_mutated: false`, and the dossier summary prints the same as `source_mutated: false`.
- **Tamper-evident.** Evidence files are digest-chained. Appending a single byte to a committed member makes verification fail with `Bundle member digest mismatch` and `sha256 mismatch: .../report.json`: `ra verify` exits `2`, `ra gate` exits `2` with `passed: false`, and the dossier build refuses to publish.
- **Reproducible.** Verification re-runs the analysis from the live repository and compares digests, rather than trusting the stored output. `verification.re_derived_from_live_repository` is only `true` when that comparison passed.
- **No side effects anywhere else.** Trial merges happen only inside a temporary clone that is removed afterwards. No network calls, no telemetry, no model in the engine.
- **Deterministic.** Standard library Python, sorted JSON, content-addressed outputs.
- **Candidate patches are isolated.** A candidate branch's patch is generated from its merge base with the baseline, so a branch that is behind `main` cannot carry unrelated baseline history into its review patch.

## Run it under NVIDIA OpenShell

The engine has been exercised inside an NVIDIA OpenShell sandbox under a policy that allowed only an approved local model endpoint. A standard-library witness (`tools/openshell_egress_witness.py`) recorded an approved `GET /v1/models` returning `200` while a `GET /api/tags` on the same healthy service was refused `403` under the OpenShell L7 policy. That witness speaks to network policy only - it is not a filesystem or credential boundary. Details and qualifications: [docs/OPENSHELL_SECURITY_WITNESS.md](docs/OPENSHELL_SECURITY_WITNESS.md).

## Tests and CI

```bash
python3 -m unittest discover -s tests -v
```

211 tests with 3 environment-specific skips (Linux-only confinement checks skip on Windows; Windows path checks skip on Linux). The suite includes long Git-history fixtures (atomic evidence bundling, restoration trial merges and stress replay); a full run on this Windows machine takes about 15-20 minutes. CI (`.github/workflows/ci.yml`) runs the suite, installs the package to check the `ra --version` entry point, `ra skill-path` and that the judge-console assets resolve from the installed package, builds the synthetic fixture, produces a census and validates the output structure on every push.

Current code/test record: **`6151b17`**, which integrates the structured/legacy fingerprint gate fix and evidence-escaping hardening on top of `9256bb6` (inert Markdown rendering for untrusted restoration evidence names) and `88fc715` (`b514f23` plus a CI-only fixture identity fix). CI run **51247306142** passed on `6151b17`; the full suite is 211 tests, OK, 3 skipped, RC=0 (842.755 s). Documentation-only commits after `6151b17` do not change code or tests. The 4:57 demo was recorded at `cf99137` (12 commits before `69048f2`); some on-screen status cards show that older snapshot (`cf99137`, 141 tests, 0 failures). The video predates the later dossier-exhibit re-render gate, the Markdown hardening, and the gate compatibility work, which are covered by current code and tests but are not claimed in the video. See `docs/R240_SUBMISSION_RECONCILIATION.md`.

The installed console script is covered end to end: `pip install .` into a clean virtual environment builds a `py3-none-any` wheel, and `ra dossier` from that installation produced the summary shown above (`needs_review`, 5 patches, `source_mutated: false`) in 35 s, with `ra verify` exiting `0`.

## Limitations and non-claims

- Repository Archaeologist **recommends**; it does not merge. Applying a patch, resolving a conflict or deleting a branch is always a human decision.
- The hash chain proves integrity (the evidence was not altered after commit), not authorship or timestamping.
- Classification is rule-based: content-equivalent and parallel-alternative detection is conservative by design, so borderline branches land in `needs_review` rather than being guessed at.
- `portfolio` and `stress` are for large local corpora and CI; `dossier` on a single repository is the primary workflow.
- The OpenShell witness demonstrates egress policy for a local endpoint. It is not an attestation of every stage of every run.

## Documentation

- [docs/OPEN_SOURCE_CONFORMANCE.md](docs/OPEN_SOURCE_CONFORMANCE.md) - evidence-grade project boundary and review declaration
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md) - a step-by-step demo script from clone to dossier
- [docs/OPENCLAW_INTEGRATION.md](docs/OPENCLAW_INTEGRATION.md) - the skill, the recorded live run, where OpenClaw fits
- [docs/OPENSHELL_SECURITY_WITNESS.md](docs/OPENSHELL_SECURITY_WITNESS.md) - the egress witness and its boundaries
- [docs/ATOMIC_EVIDENCE_BUNDLE.md](docs/ATOMIC_EVIDENCE_BUNDLE.md) - bundle format, commit and verification rules
- [docs/RESTORATION_CONTRACT.md](docs/RESTORATION_CONTRACT.md) - dispositions, trial merges, patch rules
- [docs/EVIDENCE_EXHIBIT.md](docs/EVIDENCE_EXHIBIT.md) - the offline exhibit
- [docs/RECEIPT_TRANSPARENCY.md](docs/RECEIPT_TRANSPARENCY.md) - what the execution receipt does and does not attest
- [docs/QUALIFICATION.md](docs/QUALIFICATION.md) - qualification runs and results
- [docs/UPSTREAM_EVIDENCE.md](docs/UPSTREAM_EVIDENCE.md) - real mcporter/OpenShell dossiers, patch-size fix, and what is not claimed
- [docs/PORTFOLIO_FIELD_TRIALS.md](docs/PORTFOLIO_FIELD_TRIALS.md) - five-repository operator field trial and the structured-fingerprint fix
- [SECURITY.md](SECURITY.md) - supported versions, private vulnerability reporting, security model
- [CONTRIBUTING.md](CONTRIBUTING.md) - contribution scope, reporting, and review expectations

## License

MIT. See [LICENSE](LICENSE).
