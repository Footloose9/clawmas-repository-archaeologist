# Portfolio Census R001

Status: manual hosted workflow, public repositories only.

This workflow extends the existing RaRa portfolio command into a GitHub-hosted maintenance path. It checks out the explicitly listed public portfolio repositories with complete history, records exact HEAD/ref/status fingerprints, runs the existing `ra portfolio` census, verifies that the source checkouts were unchanged, and uploads the resulting index, report, raw records, and integrity evidence as an artifact.

## Public scope

- `clawmas-repository-archaeologist`
- `clawmas-repository-archaeologist-demo`
- `agent-conformance-lab`
- `scientia-universalis`
- `hyperfabric-evolution`
- `pro-se-legal-assistant`
- `acpx`

Private repositories are deliberately excluded from this public workflow. Their names, refs, branches and findings must not enter a public artifact.

## Safeguards

- Manual `workflow_dispatch` only; no automatic merge, delete, restore, push, or branch mutation.
- GitHub-hosted execution only.
- `contents: read` permission.
- Checkout credentials are not persisted.
- Trial merges and restoration analysis occur in RaRa's disposable working corpus.
- Source HEADs, refs and worktrees are compared before and after the run.
- The artifact is evidence and recommendation output, not authorization.

## Feedback loop

A census finding can produce a narrowly scoped repository PR or a RaRa regression test. The workflow itself does not apply either. Future increments may add explicit version/pin drift records and event-triggered scheduling after this manual path is qualified.
