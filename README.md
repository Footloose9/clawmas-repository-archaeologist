# Clawmas Repository Archaeologist
Independent competition implementation, not part of the private Root or Project Brain.

## Purpose
Read-only Git archaeology with evidence-grade file fingerprints and branch ancestry, designed as a native tool for an OpenClaw agent operating inside NVIDIA OpenShell. It discovers unique contributions and exact duplicates without deleting, merging, or rewriting anything.

## Deterministic baseline tool
```text
python tools/generate_fixture.py --repo <empty-fixture-directory>
python tools/archaeologist.py --repo <fixture-directory> --baseline main --out <report.json>
python -m unittest discover -s tests -v
```

## Security contract
The archaeology tool invokes only read-only Git subcommands. It neither executes repository content nor writes into the examined Git repository. The optional report path must be separately authorized by the caller. Results include Git IDs, per-file SHA-256 hashes, ancestry, and conservative classifications. Same filename does not imply same contents. Exact content duplication does not justify deletion.

## Work remaining
Integrate as an actual OpenClaw tool or skill, demonstrate agent-directed multi-step analysis through permitted OpenShell filesystem and network policies, verify failed unauthorized operations, run recovered code tests in an isolated evaluation environment, and capture video evidence. This repository alone does not constitute a qualified OpenClaw entry.

## Competition
Workshop Wonders main track and North Pole Security sponsor track; Dec 23, 2026 11:59 PM PT deadline. North Pole Security requires OpenShell demonstration and feedback survey.
