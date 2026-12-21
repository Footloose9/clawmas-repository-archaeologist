# Demonstration runbook

**Status:** qualification record for the R213 rehearsal, retained for traceability. No footage, DEV post, or survey response is shipped in this repository.

**Current totals (2026-12-21):** 144 tests. The R213 table below is historical; for current full-suite timings see the README (about 55 s on Linux, about 11 minutes on Windows).

## Public synthetic demonstration

Use an empty output parent outside the source checkout. The commands below are the exact reproducible path used in the isolated release-candidate rehearsal.

```sh
python tools/generate_judge_ground_truth.py --repo <demo-root>/source
python tools/recoverable_run.py --repo <demo-root>/source --bundle <demo-root>/evidence
python tools/recoverable_run.py --repo <demo-root>/source --bundle <demo-root>/evidence --verify
python tools/render_evidence_brief.py --repo <demo-root>/source --bundle <demo-root>/evidence --out <demo-root>/exhibit.html
```

Expected results:

- Fixture generation exits 0 and reports ten predefined synthetic histories.
- The runner exits 0 and publishes a non-overwriting `evidence.commit` marker.
- Verification exits 0 and reports matching report/receipt/commit hashes.
- Rendering exits 0 and produces a self-contained offline HTML exhibit.
- The examined fixture remains unchanged by the archaeology runner.

Isolated release-candidate timings on Windows/Python 3.12.6/Git 2.46.2:

| Operation | Observed time |
|---|---:|
| Full tests: 67 passed, 3 skipped | 377.825 s |
| Fixture generation | 6.926 s |
| Evidence run | 11.220 s |
| Independent verification | 2.057 s |
| Offline exhibit rendering | 1.905 s |

The public synthetic workflow excluding the full test suite took approximately 22.1 seconds in this rehearsal. Do not present these timings as universal benchmarks.

## OpenClaw/OpenShell segment

R213 now establishes the complete control sequence in an existing approved OpenShell sandbox: cloud OpenClaw `exec` controlled native OpenShell execution, the source-bound runner completed, the metadata witness returned 200/403, independent verification completed, the report was transferred and inspected with OpenClaw `read`, and the final response reported hashes and terminal state. The receipt still records `native_execution=null`, `native_execution_verified=false`, and `authority_attested=false`.

Measured R213 observations are not universal benchmarks: the native runner/witness/verifier window was 5.238 seconds; the first recorded OpenClaw model turn had a 52.707-second transcript-to-recorded-response interval; the transfer/read continuation took approximately 128.431 seconds by transcript timestamps; and the complete recorded sequence including transfer/read was approximately 354.164 seconds. Cloud-model latency is not separately isolated from OpenClaw turn/persistence timing. A 105–120 second video therefore requires truthful cuts or time compression and must not be presented as uninterrupted real time.

For a new recording, use an already-approved OpenShell sandbox and a fresh evidence identity. Do not create, restart, reconfigure, or weaken the sandbox merely for the video. Record:

1. The OpenClaw conversation/tool call showing the allowed `exec`.
2. The OpenShell sandbox boundary and source-bound command.
3. The generated report and independent verifier exit 0.
4. The OpenClaw `read` result and final response.
5. The source repository status before and after.

If the native OpenClaw gateway is unavailable, do not simulate this sequence. Use the preserved R209/R213 traces as historical evidence in the write-up or record only the public synthetic workflow.

## Security segment

The current metadata witness is safe and read-only. A private supervisor-log probe now attributes the observed denial to the OpenShell L7 policy; the public demo should show only a sanitized excerpt and a matching request correlation:

```sh
python tools/openshell_egress_witness.py --base http://<authorized-local-endpoint>:11434
```

The R213 result is `/v1/models` HTTP 200 and `/api/tags` HTTP 403, with both response bodies discarded. Supervisor OCSF records correlate the denial to the same native SSH relay window as the R213 task: `/api/tags` was denied at `2026-12-17T23:58:09.688Z` under `clawmas-r166-host-egress`, reason `GET /api/tags not permitted by policy`. This is path-scoped network enforcement, not filesystem isolation.

No filesystem probe is required for this entry. A sponsor-ready video must show the real allowed task and this harmless metadata denial, using a sanitized policy excerpt and omitting sandbox IDs, gateway addresses, and private evidence paths. If the recording cannot preserve that correlation, omit the sponsor claim and retain the narrower metadata result only.

## Screen sequence and narration

1. **Problem (0–15 s):** “A filename match is not a historical match. A clean tree does not prove integrated work.” Show the synthetic branch map.
2. **Agent workflow (15–40 s):** “OpenClaw controls the bounded investigation; the evidence engine, not the model, establishes Git facts.” Show the real `exec`, OpenShell, report, and `read` sequence.
3. **Judgment (40–65 s):** Open the offline exhibit. Contrast `diverged-feature`, `exact-relocation`, `history-reverted`, and `same-head`.
4. **Integrity (65–85 s):** Show the marker and independent verifier. Show a disposable tampered report rejected, not a staged fake.
5. **Security (85–105 s):** Show the allowed task and the genuinely denied metadata request with the sanitized native OCSF correlation. Do not imply filesystem isolation.
6. **Reproducibility (105–120 s):** Show the four commands, test result, synthetic-only scope, and public repository path.

## Recovery and recording checklist

- Record real software only; do not manufacture screenshots, logs, tool calls, or denial events.
- Keep the source fixture synthetic and outside the tool's output directory.
- If a command fails, stop the take, preserve the failure receipt, and either retry under the same authorized conditions or disclose the failed take.
- Never show credentials, private paths, sandbox UUIDs, gateway addresses, or private research evidence.
- Verify the final bundle independently before showing the exhibit.
- Show no Git mutation: no merge, delete, reset, prune, or ref rewrite.
- If sponsor evidence is incomplete, enter Workshop Wonders without claiming North Pole Security qualification.

## Live judge console (preferred over a recorded video)

A judge can run the whole demonstration themselves without installing anything beyond Python 3.10+ and Git:

```sh
python tools/judge_console.py --open     # loopback only: http://127.0.0.1:8765
```

1. **Run live analysis** — the console builds the ten-branch synthetic fixture, runs `tools/run_workflow.py`
   (analysis, independent verification, offline exhibit), and streams each real step and log line as it lands.
2. **Verify** — runs `recoverable_run.py --verify` on the committed bundle and shows the exit code.
3. **Tamper test** — forges a self-consistent bundle (flips `MANUAL_REVIEW_OF_UNMERGED_HISTORY` to
   `NO_RECOVERY_REQUIRED_BY_ANCESTRY` and recomputes every digest) and shows `--verify` rejecting it because the
   report no longer matches live re-derivation.
4. **Open exhibit** — opens the generated offline HTML brief.

If a live console cannot be used, record the same sequence; never present a staged fake. The console does not
change the receipt's `native_execution_verified=false` / `authority_attested=false` flags and makes no network
requests.

## Judge console and restoration plan (R226)

Zero-install presentation (Python 3.10+ and Git only, loopback only):

```sh
python tools/judge_console.py --open        # http://127.0.0.1:8765
```

1. **Run live analysis** — builds the ten-branch fixture, runs the official wrapper and evidence commit, streams real steps.
2. **Verify** — re-runs `recoverable_run.py --verify` against the committed bundle.
3. **Tamper test** — in a scratch copy, flips review gates and recomputes report, receipt and commit digests so the chain is self-consistent; the re-deriving verifier still rejects it (`Report content differs from live re-derivation`).
4. **Distil restoration plan (the Yang)** — runs `tools/restoration_architect.py` on that same verified bundle in a disposable clone and shows one disposition per branch with downloadable patches; the source repository fingerprint must be unchanged.

Command-line equivalent for the restoration stage, reusing the bundle created above:

```sh
python tools/restoration_architect.py --repo <demo-root>/source --bundle <demo-root>/evidence --output <demo-root>/restoration
```

Expected: exit 0; `manifest.json`, `RESTORATION.md`, `patches/`; 10 dispositions (2 restoration_candidate, 2 candidate_for_human_choice, 1 requires_human_merge_resolution, 2 archive_content_equivalent, 3 archive_no_restoration); `source_repository_mutated: false`. Application of any patch is a human decision; patches are literal branch content, not semantic conflict resolutions.

Recorded R226 timings (WSL Ubuntu): full suite 83 tests 45.8 s; native Windows console live run 38.3 s including fixture generation, restore 12.7 s. Do not present these as universal benchmarks.
