# OpenClaw integration

Repository Archaeologist ships two things:

1. **A deterministic engine** (`ra`, `tools/ra_cli.py`): read-only Git archaeology that writes a hash-committed evidence bundle, re-derives it against the live repository, renders an offline exhibit, and proposes restoration patches.
2. **An OpenClaw skill** (`skills/repository-archaeologist/SKILL.md`): the operating procedure an OpenClaw agent follows to run the engine on a repository, read its outputs, and hand the owner a short, source-bound brief.

The engine never needs a model. OpenClaw is the operator: it picks the target, runs the commands with `exec`, reads the JSON with `read`, decides which branch rows need human attention, and writes `OPERATOR_BRIEF.md` with `write`. Nothing in that loop lets the model edit, merge, delete or push in the audited repository, and every number it reports has to come from the dossier on disk.

```
owner -> OpenClaw agent (skill: repository-archaeologist)
             |  exec: ra dossier <repo> --out <dir>
             v
       deterministic engine (no network, no model)
             |  analysis -> evidence bundle -> re-derivation -> restoration plan -> exhibit
             v
       <dir>/manifest.json, verification.log, restoration/RESTORATION.md, patches/*.patch, exhibit.html
             |  read
             v
       OpenClaw agent -> writes <dossier-dir>.OPERATOR_BRIEF.md beside the dossier (never inside it) -> short reply to owner
```

## Install the skill

OpenClaw discovers skills as `<workspace>/skills/<name>/SKILL.md` (on the machine used for the recorded run, the default workspace was `%USERPROFILE%\.openclaw\workspace`). Install the shipped directory straight into an agent's workspace:

```bash
openclaw skills --agent main install ./skills/repository-archaeologist
openclaw skills --agent main info repository-archaeologist --json
```

`info` reports `eligible`, `modelVisible` and `commandVisible`; the skill is ready when those are `true`. After installing the shipped directory, `info` returned `eligible: true`, `modelVisible: true`, `commandVisible: true`, with no missing binaries, environment variables or diagnostics. The skill's `description` tells the agent when to trigger it (auditing a local Git repository for unmerged, forgotten or duplicate branches).

## Make the engine callable as `ra`

Either install the package (`pip install .`, which provides the `ra` console script) or call `python3 tools/ra_cli.py` from the checkout. The skill uses `ra` first and falls back to `tools/ra_cli.py` when `ra --version` is not found, so a fresh checkout works with no install step.

## Run it headlessly

The recorded run used the OpenClaw CLI against the configured agent:

```bash
openclaw agent --agent main --model openai/gpt-5.6-luna --session-id r230-skill-live-1 --thinking low --timeout 150 --json \
  --message "Use the repository-archaeologist skill to produce a recovery dossier for the Git repository at /path/to/repo into the new output directory /path/to/repo.dossier-01. Do not modify the source repository. Follow the skill's procedure, write <dossier-dir>.OPERATOR_BRIEF.md beside the dossier directory, never inside it, and reply with the disposition, the counts from the restoration summary, and the dossier path."
```

## Recorded live run

Captured on 2026-12-20 against a synthetic ten-branch repository (two unique features, one same-path conflict, one trial-merge conflict, two parallel alternatives, four branches needing no restoration):

| Field | Value |
|---|---|
| Agent / session | `main` / `r230-skill-live-1`, OpenClaw 2026.12.13 CLI `--json`, model `openai/gpt-5.6-luna`, `--thinking low` |
| Result | `status: ok`, stop reason `stop` |
| Tool calls | 16, 0 failures (`tool_search`, `skills_read`, `dispatch_action`, `progress_card`, `exec`, `read`, `write`) |
| Agent wall time | 111 s (`durationMs: 111490`) |
| Dossier disposition | `needs_review` |
| Restoration summary | `restoration_candidate` 2, `candidate_for_human_choice` 2, `requires_human_merge_resolution` 1, `archive_content_equivalent` 2, `archive_no_restoration` 3 |
| Patches proposed | 5 |
| Source mutated | `false` (fingerprint identical before and after) |
| Re-derived from live repository | `true` |
| Token usage / cost | 24,100 input, 2,134 output tokens; cost `$0.0111` |
| Files the agent wrote | `<dossier-dir>.OPERATOR_BRIEF.md` (beside the dossier directory, never inside it); the engine wrote the rest |

The brief the agent wrote contained the repository identity, the engine version, the disposition, every summary count, a five-row review table with branch, disposition, reason and patch path, the integrity block with the `evidence.commit` digest, an explicit "nothing was merged, deleted, moved or pushed" statement, and the owner's next step. All of it is readable from `restoration/RESTORATION.md` and `manifest.json`; the skill forbids inventing rows or counts. A sanitized copy is in [`docs/examples/OPERATOR_BRIEF.example.md`](examples/OPERATOR_BRIEF.example.md), and the run's non-sensitive metadata is in [`docs/examples/live_run_summary.json`](examples/live_run_summary.json).

## Where OpenClaw fits

- **Trigger and scope** - the model reads the skill, decides the audit is in scope, and confirms one target path instead of guessing.
- **Tool use** - `exec` runs the engine; `read` pulls the exact fields out of `manifest.json` and `RESTORATION.md`; `write` produces the operator brief. There is no hidden state between steps: the dossier on disk is the hand-off.
- **Judgment** - the engine classifies branches and writes patches, but it never decides for the owner. The agent turns the classification into a short review list and states plainly that patches need human approval.
- **Refusal** - when a stage fails, or a bundle digest does not match, the skill tells the agent to stop and report the exit code and error text. The engine's fail-closed checks are in the deterministic layer, not in the prompt.

## What the engine guarantees on its own

- No writes, merges, resets, checkouts or deletions in the source repository; a before/after fingerprint proves it.
- Evidence is hash-chained: appending one byte to any member makes `ra verify` exit non-zero with `Bundle member digest mismatch`.
- Trial merges happen only in a disposable clone that is deleted afterwards.
- Output and exit codes are stable JSON, so an agent (or a CI job) can consume them without parsing prose.

## Optional: run without a model

```bash
ra dossier /path/to/repo --out /path/to/repo.dossier-01
ra verify /path/to/repo --bundle /path/to/repo.dossier-01/analysis/evidence
```

The same dossier appears with no agent in the loop; the skill only wraps this in the operator conversation.
