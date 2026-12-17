# Qualification evidence: OpenShell-native archaeology prototype

**Status:** Functional sandbox workload and negative security control confirmed. **Not yet a completed autonomous OpenClaw entry.**

## Scope

- Competition: DEV OpenClaw Round 2, *Workshop Wonders* main track and *North Pole Security* sponsor track.
- Runtime: NemoClaw v0.1.0, pinned OpenClaw 2026.11.13, NVIDIA OpenShell.
- Sandbox: `assistantwin`. Effective OpenShell policy version 2, SHA-256 `61b1553e34a188fbd36339cf9d9092a4894c713949572dbbf448dae95690a87f`.
- Fixture contains four synthetic development branches. No third-party or private repository content.

## Positive execution evidence

1. Native WSL staging assembled the six-file public implementation and synthetic Git benchmark into `r147b-archaeologist.tar.gz`.
2. Source archive SHA-256: `54391c1acf1c2ed5304e9d273bfba126c5764f37ce49de906e65e2d6fa81299a`.
3. `openshell sandbox upload` transferred the archive into `assistantwin`; the sandbox's SHA-256 was identical.
4. Native `openshell sandbox exec` extracted the archive into `/sandbox/workspace`.
5. Native execution of `python3.14 tools/archaeologist.py --repo benchmark-case --baseline main --out R148_CENSUS.json` returned exit code **0**.
6. Result SHA-256: `68edf310eda32eead6772accfbc297d38ce79c7a845735d4bc0cb09a2d53ff2f`. Report contains four branch ancestry and content-fingerprint classifications.
7. Native sandbox `python3.14 -m unittest discover -s tests -v` completed **1 test, OK, exit 0**.

Host-side independent evidence: fixture census SHA-256 `73C69276D2B5942D2E19F2908B4A556BAA41631901879335B0AC53781BA9F91D`. Host and sandbox JSON hashes differ because the report records the repository's absolute path; the classifications are independently asserted by tests.

**Cross-environment verification (R151):** The sandbox report was downloaded via the native OpenShell CLI and compared with the separately computed WSL host report. All canonical branch, commit, ancestry, file-status, Git-blob, and SHA-256 evidence fields matched exactly after excluding the expected absolute repository-path difference. The comparison returned `R151_CANONICAL_BRANCH_EVIDENCE_MATCH=TRUE`.

**Independent public CI:** GitHub Actions run [49961529681](https://github.com/Footloose9/clawmas-repository-archaeologist/actions/runs/49961529681) completed successfully at commit `ea5af6dc0f1493c4c06d0d9e1582b09ff510154e`, passing unit tests, fresh fixture generation, census generation, and JSON validation.

## Negative security control

An explicit `git ls-remote https://github.com/Footloose9/clawmas-repository-archaeologist.git HEAD` invoked inside `assistantwin` failed (exit **128**). OpenShell supervisor independently logged:

```text
Denied staged transparent connection destination=198.18.0.4:443
reason=endpoint github.com:443 is not allowed by any policy
```

The external repository is public; the failure was due to network policy, not absent authentication. The allowed local filesystem archaeology operation and the denied external Git operation were exercised in the **same existing sandbox**, without widening policy.

## R155: Host-local structured tool-call qualification

A Windows-loopback Ollama Chat Completions request to `nemotron-3-nano:4b` supplied a read-only synthetic `archaeology_census(repo, baseline)` function schema, with `tool_choice=required`. The model returned a **structured** `tool_calls` response with function `archaeology_census`, arguments `{"repo":"benchmark-case","baseline":"main"}`, and `finish_reason=tool_calls`. The probe completed with exit code **0** (59.16 seconds, host-local CPU inference). This is a **model protocol qualification only**: no tool executed, no agent turn occurred, and the OpenShell inference route remains unproven.

Two independent integration blockers remain: Windows Ollama listens on loopback only while WSL requests to Windows interface addresses time out; and the preserved NemoClaw deployment records an unfinished apply with Fabric diagnostics reporting `openclaw_gateway_start_timeout`. Neither should be disguised as successful autonomous operation. Existing OpenShell policy was not relaxed.

## Open issues

- OpenClaw itself has not yet initiated the archaeology tool from an agent reasoning turn. The demonstration is a native sandbox tool execution, not full agent autonomy.
- Local Ollama's approved `/v1/**` endpoint has not returned a response. The OpenShell supervisor mapped `host.docker.internal` to `127.0.0.1` and logged `NET:FAIL` on port 11434. Neither policy denial nor a working inference route has been established for that approved destination.
- Managed Fabric agent startup previously timed out; independently started OpenClaw reached ready at approximately 72.3 seconds, beyond Fabric's 60-second default deadline.
- Contest eligibility still requires a meaningful OpenClaw-controlled workflow, a short video showing OpenShell in action, submission through DEV, and the mandatory OpenShell feedback survey for the NVIDIA award.

## Reproduction

```bash
python tools/generate_fixture.py --repo /path/to/new-empty-fixture
python tools/archaeologist.py --repo /path/to/new-empty-fixture --baseline main --out /path/to/census.json
python -m unittest discover -s tests -v
```

Use NVIDIA's supported OpenShell CLI to upload only a synthetic fixture and invoke the script inside a restricted sandbox. Do not broadly enable network egress, disable sandbox policy, or publish credentials.

Official challenge: https://dev.to/challenges/openclaw-2026-12-16
