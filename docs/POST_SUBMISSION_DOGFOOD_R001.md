# Post-Submission Dogfooding R001

Status: 2026-12-24

This document establishes the post-submission development lane for Repository Archaeologist + Restoration Architect (RaRa). It does not alter the preserved competition references and makes no retroactive change to the Workshop Wonders submission.

## Preserved submission references

| Artifact | Repository | Reference | Role |
|---|---|---|---|
| Public submission snapshot | `Footloose9/clawmas-repository-archaeologist` | `preservation/competition-submission-20261223` -> `a183caf2abe765e7d7e548665b71a5554d23d79e` | Final public `main` snapshot identified from the repository record |
| Tested submission code tree | `Footloose9/clawmas-repository-archaeologist` | `preservation/competition-code-6151b17-20261223` -> `6151b17ca580923cc6604a9a2ff0fee8352f501a` | Code tree cited by the live DEV post; 211-test record |
| Published demo package | `Footloose9/clawmas-repository-archaeologist-demo` | `preservation/competition-demo-20261223` -> `23058ff8431adbedfb4b9443063d97cbe6f39631` | Pre-development public demo page and video package |

The preservation branches are named references, not cryptographic tags or branch-protection rules. They must not be moved or used as development bases. If stronger immutability is required later, create signed/tagged release objects through an explicitly authorized release procedure.

The live submission reconciliation records the 4:57 video separately: it was recorded at `cf99137`, with SHA-256 `c9cf61879fab44e896d441490efc923302442aa90242cb0694f89e9029f6febb`. The video snapshot and the later tested code tree are disclosed separately; neither claim is silently substituted for the other.

## Development boundary

All post-submission work begins from:

`post-submission/dogfood-r001-20261224`

No post-submission commit may rewrite the preserved refs, retroactively change the submission record, or present a later result as if it were part of the submitted artifact.

The public repository record does not independently prove private survey completion. That administrative fact is outside this engineering branch and is not needed for post-submission development.

## Operating constraints

- RaRa remains read-only with respect to every audited source repository.
- Portfolio changes are proposed as ordinary, reviewable pull requests.
- No local model inference, Ollama changes, background inference workers, or laptop configuration changes are part of this workstream.
- Hosted GitHub CI and cloud execution are the qualification path.
- A discovery is recorded as evidence first; it is not treated as an authorization to merge, delete, restore, or publish.
- Repository-specific usefulness takes precedence over a mandatory shared runtime or a forced monorepo.

## Dogfooding sequence

1. **Self-audit.** Use the existing synthetic and adversarial fixtures as RaRa's first controlled subject. Confirm that the dossier, evidence bundle, restoration plan, rendered exhibit, and CI gate remain mutually consistent. Any defect becomes a focused regression test and a separate PR change.
2. **Portfolio audit.** Apply the read-only workflow to the public portfolio repositories that are in scope. Record branch identity, baseline, evidence digest, disposition, and source-mutation result. Do not treat same-name branches or forks as identical without content evidence.
3. **Interoperability exchange.** Feed only reproducible, source-bound outputs into Agent Conformance Lab, Scientia Universalis, Hyperfabric Evolution, Pro Se Legal Assistant, and ACPX. Each repository remains independently useful and may consume a report without importing RaRa as a mandatory dependency.
4. **Upstream work.** Use the resulting evidence to select narrowly scoped compatibility fixes or documentation improvements. Every upstream contribution remains separately reviewable and rights-qualified.

## First post-submission deliverables

- Keep the preservation references above unchanged.
- Run the self-audit through hosted CI.
- Add regression coverage only where the self-audit identifies a reproducible defect or an untested invariant.
- Produce a compact portfolio field-trial report with exact repository refs and evidence digests.
- Use the field-trial findings to prioritize interoperability work; do not create a model leaderboard or start local inference.

