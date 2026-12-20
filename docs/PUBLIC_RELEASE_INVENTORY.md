# Proposed public release inventory

**Status:** review-only release candidate. No commit, push, publication, or deletion has occurred. The candidate is fully regression-tested and fingerprinted but still requires human release authorization.

## Source and history boundary

- Base: public `origin/main` at `679f88bfa6f9cca0074b8f4ccc564ef7a6fa5675`.
- Private competition commits are not reachable from this candidate.
- The candidate contains selected file contents only; it does not merge the private branch.
- The private development branch and R209 evidence remain preserved separately.

## Selected release files

### Existing public base

- `.github/workflows/ci.yml`
- `.gitignore`
- `LICENSE`
- `README.md`
- `docs/QUALIFICATION.md`
- `tests/test_archaeologist.py`
- `tools/archaeologist.py`
- `tools/generate_fixture.py`

### Reviewed implementation additions or changes

- `tools/archaeologist.py`
- `tools/archaeologist_v2.py`
- `tools/execution_receipt.py`
- `tools/generate_judge_ground_truth.py`
- `tools/generate_operational_shape_fixture.py`
- `tools/openshell_egress_witness.py`
- `tools/recoverable_run.py`
- `tools/render_evidence_brief.py`
- `tools/report_output.py`

### Reviewed tests

- `tests/test_archaeologist_adversarial.py`
- `tests/test_archaeologist_v2.py`
- `tests/test_atomic_bundle.py`
- `tests/test_execution_receipt.py`
- `tests/test_judge_ground_truth.py`
- `tests/test_object_identity.py`
- `tests/test_openshell_egress_witness.py`
- `tests/test_operational_shape_fixture.py`
- `tests/test_persistent_receipt.py`
- `tests/test_render_evidence_brief.py`
- `tests/test_report_output.py`

### Reviewed documentation and exhibits

- `docs/ATOMIC_EVIDENCE_BUNDLE.md`
- `docs/COMPETITION_CROSSWALK.md`
- `docs/DEMO_RUNBOOK.md`
- `docs/DEV_ENTRY_DRAFT.md`
- `docs/EVIDENCE_EXHIBIT.md`
- `docs/LINKED_WORKTREE_EVIDENCE.md`
- `docs/NVIDIA_SURVEY_PREP.md`
- `docs/OPENCLAW_AGENT_QUALIFICATION.md`
- `docs/OPENSHELL_SECURITY_WITNESS.md`
- `docs/QUALIFICATION.md`
- `docs/SUBMISSION_DRAFT.md`

## Confidentiality assessment

The candidate contains synthetic Git fixtures, public-safe implementation, tests, documentation, and offline exhibits. It does not contain R209 evidence bundles, private sandbox paths or identifiers, gateway addresses, host-specific research paths, credentials, tokens, private repositories, or production data.

The candidate does not expose the private competition commit graph. Public claims remain limited to measured synthetic behavior and explicitly identified OpenClaw/OpenShell evidence boundaries. It does not claim universal filesystem isolation, guaranteed crash durability, cryptographic provenance, autonomous deletion authority, or same-workflow North Pole Security qualification.

## Verification receipts

- Proposed tree before the final documentation-only update: `b0feb8582156640b8b04894de284205b63b4a1ed`.
- Full regression on the exact clean candidate: **67 passed, 3 Linux-only skips, 0 failures**, 381.377 seconds.
- Staged diff check: passed.
- Confidentiality scan: no host paths, sandbox IDs, credentials, or private runtime identifiers found.
- R213 same-workflow qualification: native runner, witness, and verifier all exited 0; `/v1/models` was allowed and `/api/tags` was denied by the native L7 policy; OpenClaw read and independent host hashing completed.

The final documentation-only update changes the tree fingerprint and must be restaged and fingerprinted again before authorization. The full regression code surface is unchanged, but the final tree must be checked as a whole.

## Required final authorization checks

1. Stage the current candidate and record the final tree ID.
2. Run `git diff --cached --check`.
3. Re-scan staged content for credentials, private paths, and unsupported claims.
4. Human-review the DEV article, video, survey, eligibility, and release diff.
5. Commit and push only after explicit authorization.
