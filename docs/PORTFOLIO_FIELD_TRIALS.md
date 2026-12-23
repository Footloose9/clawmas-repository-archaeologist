# Portfolio field trials

A separate operator worker, using an independent working copy of the restoration archaeologist rather than this checkout, ran five additional local repositories on 2026-12-22. Each run produced a gate-qualified dossier; every repository was left unmodified (`mutates_repository: false`).

| Repository | Source head | Disposition | Archive | Human choice | Restoration | Gate |
| --- | --- | --- | ---: | ---: | ---: | --- |
| acpx-config-test-R016 | `613e95c641a6` | `needs_review` | 1 | 18 | 4 | passed |
| agent-conformance-lab | `5a1587241d3e` | `needs_review` | 4 | 6 | 2 | passed |
| hyperfabric-evolution | `12afb02def68` | `needs_review` | 0 | 9 | 0 | passed |
| pro-se-legal-assistant | `f3abca47f53f` | `needs_review` | 17 | 5 | 1 | passed |
| scientia-universalis | `fc31dd415385` | no findings | 0 | 0 | 0 | passed |
| **Total** | | | **22** | **38** | **7** | **5/5 passed** |

The 67 findings were classified into archive, human-choice and restoration candidates for human review. The runs produced no automatic deletion, merge or application; restoration remains a reviewable proposal, not a source mutation.

## Defect found and integrated

The field trials exposed one compatibility defect in the gate: dossiers emitted a structured source fingerprint (`head`, `refs`, `symbolic_head`) while `tools/ci_gate.py` accepted only the legacy string form, so clean dossiers could fail the invariant check. The candidate fix accepts the structured object while retaining string compatibility and adds regression coverage for unchanged, changed and malformed structured fingerprints.

That fix is integrated in this tree in `tools/ci_gate.py` and `tests/test_ci_gate.py`. Independent end-to-end confirmation: after the change, `python tools/ci_gate.py --dossier <fresh mcporter dossier> --repo <mcporter worktree>` returned `passed: true` with `problems: []`, exit code 0.

## Provenance

The operator briefs and dossiers were produced locally on 2026-12-22 under `Documents/_RaRa_Dossiers` and `Documents/_RaRa_Work/rara-gate-fix-20261222`, outside this repository. Repository heads above are the short forms recorded in those briefs.
