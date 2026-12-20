# Repository Archaeologist

**Recover forgotten engineering knowledge. Never let a guessed duplicate become an unauthorized deletion.**

Repository Archaeologist is a deterministic, read-only Git archaeology engine with inspectable content hashes, branch ancestry, conservative recovery decisions, and separately committed evidence bundles. It is being qualified for an OpenClaw-powered workflow inside NVIDIA OpenShell for the 2026 Clawmas challenge.

It is an independent competition project and does not claim authority over any external system.

## The distinction that matters

The tool refuses to conflate:

- The **same filename** with the same file contents.
- The **same bytes** with the same historical identity or meaning.
- A **clean tree** with a fully integrated branch history.
- An **exact-content relocation candidate** with proven rename intent.
- A **valid deterministic report** with independently proven autonomous agent action.
- A **review recommendation** with permission to merge, prune, delete, or publish.

## Run on a real local Git repository (no GitHub required)

The judge console and a corpus runner work on any ordinary Git repository on
this machine, by path, using only local refs:

```sh
python tools/judge_console.py --port 8798            # enter a repository path in the page
python tools/run_local_corpus.py --scan "$HOME" --work-dir <scratch>/corpus --list-only
python tools/run_local_corpus.py --scan "$HOME" --work-dir <scratch>/corpus --workers 10
```

A host-agnostic sweep over 337 local laptop repositories and 12 GitHub clones is
recorded in [`docs/LOCAL_REPOSITORY_VALIDATION.md`](docs/LOCAL_REPOSITORY_VALIDATION.md)
(raw records in `docs/validation/`).

## Run a reproducible synthetic case

Requires Python 3.10+ and Git. Run in an empty output parent outside the source repository. For example:

```sh
mkdir -p /tmp/archaeologist-demo
python tools/generate_judge_ground_truth.py --repo /tmp/archaeologist-demo/source
python tools/recoverable_run.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence
python tools/recoverable_run.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence --verify
python tools/render_evidence_brief.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence --out /tmp/archaeologist-demo/exhibit.html
```

The output parent must already exist. Neither a nonempty fixture destination nor an existing HTML output file is overwritten. Open the generated offline HTML in a browser to inspect all ten known-outcome branches.

Those ten branches include an ancestor already contained in the baseline, an identical head, divergent history, conflicting edits, unique content, exact duplicates, a relocation candidate, reverted history, and two byte-equivalent parallel alternatives. The expected lineage classifications are defined independently in the generator and checked by unit tests.

For a 432-file synthetic baseline with three operational-shape variants:

```sh
python tools/generate_operational_shape_fixture.py --repo /tmp/operational-shape
python tools/archaeologist_v2.py --repo /tmp/operational-shape --baseline main --out /tmp/operational-report.json
```

The operational fixture is wholly synthetic. It does not contain code from a real private worktree.

## Live judge console (zero-install presentation)

Instead of a pre-recorded video, the candidate ships a local presentation console that runs the **official tools live** on a fresh synthetic fixture and streams their real output to the browser. It needs only Python 3.10+ and Git on the judge machine; no Blender, Node, or network connection.

```sh
python tools/judge_console.py --open        # http://127.0.0.1:8765
```

The console is stdlib-only (`http.server.ThreadingHTTPServer`, bound to loopback) and is a presentation layer, not a second workflow controller: every action invokes the shipped scripts (`tools/generate_judge_ground_truth.py`, `tools/run_workflow.py`, `tools/recoverable_run.py --verify`, `tools/render_evidence_brief.py`) as subprocesses inside a private temporary directory. It never writes to the source repository and rejects non-loopback `Host` headers. From the browser a judge can:

- **Run live analysis** — creates the ten-branch synthetic fixture, runs the official wrapper (analysis, independent verification, offline exhibit) and the atomic evidence commit, and shows each step as it completes together with per-branch lineage classifications and recovery-review gates.
- **Verify** — re-runs `recoverable_run.py --verify` against the committed bundle and shows the exit code and output.
- **Tamper test** — copies the bundle to a scratch directory, flips every `MANUAL_REVIEW_OF_UNMERGED_HISTORY` gate to `NO_RECOVERY_REQUIRED_BY_ANCESTRY`, recomputes the report, receipt and commit digests so the whole hash chain is self-consistent, and then runs `--verify`. Because verification now re-derives the report from the live repository, the forgery is rejected with `Report content differs from live re-derivation` while the chain itself still validates.
- **Open exhibit** — loads the generated offline HTML evidence brief in a new tab.
- **Distil restoration plan (the Yang)** — invokes `tools/restoration_architect.py` on the job's own verified bundle and shows a disposition table for every branch, with downloadable candidate patches and the cumulative integration patch.
- **Contract** — the companion stage's separate authorization boundary is documented in [`docs/RESTORATION_CONTRACT.md`](docs/RESTORATION_CONTRACT.md); the baseline read-only contract remains [`docs/OPEN_SOURCE_CONFORMANCE.md`](docs/OPEN_SOURCE_CONFORMANCE.md).

The console reports the receipt's own honest flags (`native_execution_verified=false`, `authority_attested=false`); it does not claim cryptographic attestation.



## Restoration Architect: the Yang

Archaeology establishes what the past contains. Restoration decides what, if anything, should be done about it — without doing it on the owner's behalf. `tools/restoration_architect.py` is a separate post-archaeology stage: it consumes a committed evidence bundle only after `verify_bundle(..., rederive=True)` re-verifies it against the live repository, then distils every branch in the census into a concrete disposition.

| Disposition | Meaning | Artifact |
|---|---|---|
| `restoration_candidate` | commits absent from the baseline, cleanly trial-integrated | per-branch patch, included in the cumulative patch |
| `candidate_for_human_choice` | byte-equivalent alternatives on different branches | one standalone candidate patch per branch; never auto-chosen |
| `requires_human_merge_resolution` | trial merge conflicts | conflict paths and merge detail; nothing forced |
| `archive_content_equivalent` | content already present (duplicate or relocated) | evidence-backed reason, no patch |
| `archive_no_restoration` | ancestry already includes it, same head, or already reverted | evidence-backed reason, no patch |

Every trial merge, cherry-pick and `git apply --check` happens inside a disposable clone in a private temporary directory. The examined repository is fingerprinted (HEAD and refs) before and after; the plan must record `source_repository_mutated: false`, and an `--output` path inside the source repository is refused. The cumulative `patches/restoration-integration.patch` is not trusted on faith: after trial integration the architect exports the diff, resets the disposable clone to the baseline, applies the cumulative patch, and asserts that the resulting tree hash equals the trial-integrated tree hash.

```sh
python tools/restoration_architect.py --repo <demo-root>/source --bundle <demo-root>/evidence --output <demo-root>/restoration
```

Outputs: `manifest.json` (machine-readable plan, schema `clawmas.archaeologist.restoration.v1`), `RESTORATION.md` (human-readable rationale table), and `patches/`. On the ten-branch judge fixture the plan is 10 entries: 2 `restoration_candidate` (cleanly trial-integrated), 2 `candidate_for_human_choice`, 1 `requires_human_merge_resolution`, 2 `archive_content_equivalent`, 3 `archive_no_restoration`; the cumulative patch applied to baseline `01fd4da…` reproduces the recorded integration tree `cbab4169…`.

Scope boundary: a candidate patch carries the branch's literal content. It is not a semantic conflict resolution — the architect never invents one and never resolves a conflict marker or competing constant in the owner's favour. Anything uncertain stays a candidate or a human-merge requirement. Nothing is auto-merged, auto-moved, or auto-deleted in the examined repository; application is a human decision. An optional `--check "<command>"` runs a validation command inside the restored disposable clone and records its exit code and output; it is confined to the disposable clone and never touches the source repository.


## Engine and evidence architecture

1. **Git census:** examines repository metadata, object references, merge bases, complete tree identities and blob fingerprints. Supports conventional and linked-worktree checkouts with explicit layout checks.
2. **Conservative interpretation:** separates same-head, ancestor, divergent, incomplete, and unrelated histories. Exact content may be suggested as a relocation candidate but does not imply intent.
3. **Receipt:** binds report digest to the repository, ancestry boundary, engine identity, and baseline reference snapshot; distinguishes observation from authority.
4. **Recoverable publication:** writes a private staged report and receipt, then atomically publishes a no-overwrite commit marker. Interrupted stages are preserved for review. Atomic visibility is not a blanket claim of crash durability or adversarial authenticity.
5. **Offline exhibit:** verifies the marker and receipt against the live source checkout before producing static HTML. No scripts, remote fonts, hosted services, or network requests are used to display evidence.

**No source code is executed from the examined repository. No automatic Git merge, delete, reset, or prune operation is authorized.** Reports must be written outside the examined repository.

## NVIDIA OpenShell security witness

The companion script `tools/openshell_egress_witness.py` issues only two read-only HTTP GET metadata requests to a user-selected local Ollama endpoint. In a recorded native OpenShell run, `/v1/models` returned HTTP 200 and `/api/tags` returned HTTP 403; an independent host-local comparison returned HTTP 200 for `/api/tags`. A private read-only supervisor-log probe separately recorded the allowed and denied requests and the L7 policy reason, establishing attribution for this metadata witness. This does not prove filesystem isolation or attribution to the R209 OpenClaw task; the receipt still records no native execution or authority attestation.

See [security witness](docs/OPENSHELL_SECURITY_WITNESS.md).

## Tests

```sh
python -m unittest discover -s tests -v
```

Latest recorded Linux run (R226 candidate): **84 passed, 0 failed, 0 skipped** (`python3 -m unittest discover -s tests -v`, Python 3 on WSL Ubuntu, 33.9 s). The suite covers ancestry, exact-content reasoning, shallow and linked-worktree identity, concurrent/interrupted evidence publication, digest-chain tamper rejection, re-derivation rejection of a self-consistent forgery, receipt verification, offline exhibit rendering, and the restoration architect (dispositions, cumulative-patch tree reproduction, forged-bundle refusal, output separation, source preservation, validation command execution). Earlier historical records: R209 full regression **67 passed, 3 Linux-only skips**; targeted adversarial/regression run **52 passed, 3 Linux-only skips**.

Supporting notes: [scale validation](docs/SCALE_VALIDATION.md), [linked worktrees](docs/LINKED_WORKTREE_EVIDENCE.md), [atomic evidence](docs/ATOMIC_EVIDENCE_BUNDLE.md), [offline exhibit](docs/EVIDENCE_EXHIBIT.md), [qualification](docs/QUALIFICATION.md), [official competition crosswalk](docs/COMPETITION_CROSSWALK.md), [demonstration runbook](docs/DEMO_RUNBOOK.md), [DEV entry draft](docs/DEV_ENTRY_DRAFT.md), [NVIDIA survey preparation](docs/NVIDIA_SURVEY_PREP.md), and [public release inventory](docs/PUBLIC_RELEASE_INVENTORY.md).

## Qualification state

A subsequent recorded R213 workflow correlated OpenClaw-controlled native execution, independent verification and the OpenShell L7 metadata denial in the same execution window. Runner, verifier and witness exited 0; the source remained clean. The receipt still does not attest native execution or authority. The exact qualified release tree passed 67 tests with three Linux-only skips and no failures. The video and submission remain pending. Earlier R209 evidence is retained below as historical context.

R209 completed a cloud-backed OpenClaw turn using `openai/gpt-5.6-luna` to control an existing OpenShell sandbox. The agent invoked OpenClaw `exec` for the source-bound archaeology runner, used OpenClaw `read` to inspect the delivered report, and returned a final response. Runner and independent verifier both exited 0; the report SHA-256 is `da35788cf1d7990f49ed76920ce3e0a614bdac2063e74625c96c1b741d798e36`; the receipt SHA-256 is `455a93db99d6e974fa3df0772a7b6e28835a6374d24731020ac1664b47407388`; the commit/marker SHA-256 is `3d3e2e508920e8546696bb21ba64ed94a3cec88402f51e5666e4052bec6fd9aa`.

The archaeology receipt deliberately records `native_execution_verified=false` and `authority_attested=false`. The cloud OpenClaw trace and independent verifier establish a fresh controlled execution; they do not by themselves provide cryptographic OpenShell supervisor attestation. Native supervisor attribution is now available for the separate metadata witness, but exact correlation to the R209 task and a screen recording remain open. The DEV entry, public release, and NVIDIA feedback survey remain incomplete. No private source, secrets, or production repositories are included in the synthetic fixtures.

## R222–R224 status (hardened wrapper, native execution, agent integration)

- R222 hardened `tools/run_workflow.py`: launch errors and interrupts now preserve partial evidence, artifact
  digests are bound into the summary, no-clobber and missing-repo paths fail cleanly, and the summary points at
  the real committed root (`evidence.commit`) instead of a path that never becomes visible. Targeted tests: 7/7.
- R223 ran the hardened workflow inside NVIDIA OpenShell sandbox `assistantwin` on a durable fixture, produced the
  L7 allow/deny witness inside the sandbox, and corroborated it with supervisor OCSF records and a policy-free
  same-image comparison (`/v1/models` 200, `/api/tags` 403).
- R224 updated the public-safe candidate with the hardened wrapper and its test, re-ran the workflow end to end
  inside the sandbox (success, four steps exit 0, independent verification exit 0), and re-ran the full suite
  on Linux: 75 passed, 0 failed, 0 skipped (3 subtests).
- R224 agent integration attempts (embedded local and gateway, fresh and reused sessions) produced clean turns
  but no tool call: the local 4B model answers in prose. The only genuine native OpenClaw `exec` invocation on
  record remains the historical R205 event (session `e69056d8-8140-4fc9-801d-e0afc303c5bf`, event 8). A
  genuine agent-directed loop is therefore not claimed. See
  `R224_NATIVE_SANDBOX_EVIDENCE\R224_AGENT_INTEGRATION_AND_PUBLIC_PACKAGE.md`.
- The receipt still records `native_execution_verified=false` and `authority_attested=false`. Video, public push,
  and submission remain pending and require explicit owner approval.

## R225 adversarial hardening and live presentation

- `verify_bundle` now defaults to `rederive=True`: after checking the digest chain (`report` -> `receipt` -> `commit.json` -> `evidence.commit` marker), it re-analyzes the live repository and requires the re-derived report bytes to equal the stored `report.json`. `recoverable_run.py --verify` therefore rejects a bundle whose hash chain was recomputed after its content was altered.
- `tests/test_rederivation.py` adds two adversarial cases: a fully re-forged, internally consistent bundle is rejected (`Report content differs from live re-derivation`), and a repository changed after the evidence commit is rejected. Full suite: 77 passed.
- `tools/judge_console.py` plus `tools/judge_console_assets/` add the zero-install live presentation console described above. It is loopback-only, never mutates the repository or an evidence bundle, and drives only the official scripts.
- The receipt still records `native_execution_verified=false` and `authority_attested=false`. No agent-directed OpenClaw `exec` loop is claimed. Public push and submission remain pending explicit owner approval.

## Unified command line (`ra`)

The pipeline is exposed through one installable, standard-library-only entry
point (Python 3.10+, no runtime dependencies):

```sh
uv venv .venv && uv pip install --python .venv/Scripts/python.exe .
.venv/Scripts/ra --help
# or, without installing: python tools/ra_cli.py --help
```

| Command | Purpose |
|---|---|
| `ra analyze REPO --out DIR` | Read-only analysis, verification and offline exhibit |
| `ra verify REPO --bundle BASE` | Re-derive the report from the live repository and fail closed on drift |
| `ra restore REPO --bundle BASE --output DIR` | Restoration plan and patches in a disposable clone |
| `ra dossier REPO --out DIR` | One review bundle: evidence, verification log, restoration plan, patches, exhibit, manifest |
| `ra portfolio REPO... --out DIR` | Local-only multi-repository run with ranked recovery index (`--scan DIR` or JSON list also accepted) |
| `ra report --corpus LABEL=PATH --out-dir DIR` | Deterministic qualification report from run corpora |
| `ra gate --dossier DIR [--repo REPO] [--baseline BASE]` | CI gate for a review dossier: verify every manifest digest, invariant and evidence re-derivation; exits 2 fail-closed on any drift |
| `ra series --repo REPO --synthesis FILE --branch NAME ... --out DIR [--check CMD ...]` | Apply a chosen order of independent branches in a disposable clone, verify each step, and keep only the validated prefix; source is fingerprinted and untouched |
| `ra synthesize --report REPORT [--out FILE]` | Group unrecovered branches from a census report into deterministic human-review clusters; reads no repository and grants no authority |
| `ra stress [--work-dir DIR --out DIR]` | Build a hostile local Git corpus and drive the read-only tools over it, fingerprinting every source before and after |

`dossier` writes `manifest.json` with SHA-256 digests for every produced file,
asserts that the source repository fingerprint is identical before and after,
and labels the outcome `success`, `needs_review` or `failed_closed`. Nothing is
merged, deleted or rewritten; `auto_merge` and `auto_delete` are always false.
For `verify` and `restore`, `BASE` is the published evidence root whose
committed marker is `BASE.commit` (for example `DIR/evidence` with marker
`DIR/evidence.commit`). On Windows, all console children of `ra` are launched
with `CREATE_NO_WINDOW` so automation does not flash terminal windows.

## Hostile-corpus stress run

`ra stress` builds a set of deliberately awkward Git repositories on the local
disk (spaces and Unicode in paths, a detached HEAD, a shallow clone, a broken
linked-worktree pointer, bare and empty repositories, binary blobs, and a
repository with hundreds of branches) and then drives `run_workflow` over each
one. Every fixture is generated locally with Git; nothing is fetched over the
network. Source repositories are fingerprinted before and after each attempt,
and the report states whether each case was analysed, failed closed, or skipped
without mutating the source. The default corpus includes an 851-branch
repository, which is the slow case (about 14 minutes on the development
laptop because every branch costs several Git process launches and analysis is
repeated during verification); pass `--only CASE` to run a subset while
iterating. Its per-case ceiling is 1,800 seconds. Results land in `stress_report.json` and `stress_records.jsonl`
under the output directory, with raw per-case logs beside them.


## Cross-branch synthesis

A census of a multi-branch repository records which files each unrecovered
branch changes. `ra synthesize REPORT` reads that report (a `report.json` or a
bundle/output directory containing one) and groups branches that share changed
paths or carry byte-identical content. Each cluster is reported as
`requires_human_choice` with the path variants side by side; independent
branches appear in a deterministic `recovery_order`. The synthesis is a pure
function of the report: it opens no repository, starts no Git process, makes no
network request, and sets `auto_merge_authorized` and `auto_delete_authorized`
to false everywhere. Equivalence proves shared bytes, not interchangeable
intent or a safe merge.

## License

## Verification-backed patch series

`ra series` takes a synthesis and a human-chosen order of independent branches and tries them in a disposable clone of the source repository. Each branch becomes a commit; an optional `--check` command runs after every step, and the first conflict or failed check halts the series. Only the validated prefix is retained in `series.patch` and per-step patches under `steps/`. The source repository is fingerprinted before and after and must match. The clone is removed when the run ends. A passing series is still a review artifact: the source is not merged, deleted, or pushed, and `mutates_repository` stays false.

## CI gate

`ra gate --dossier DIR` turns a dossier into a fail-closed CI check. It verifies every file listed in the dossier manifest (sha256 and size), rejects missing or unexpected files, checks that the invariants still hold (`source_repository_mutated` false, `recommendation_only` true, fingerprints equal, automatic merge/delete disabled), and re-derives the evidence from the live repository before exiting 0. Any failure exits 2 and prints the problems as JSON. Use `--repo PATH` when a CI job checks out the repository at a different path, and `--baseline NAME` if the branch name differs. The gate only reads.
