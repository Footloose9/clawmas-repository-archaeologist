# Increment 3 validation: hostile corpus, synthesis, patch series and CI gate

Four slices were built and committed separately on 2026-12-20. Each is read-only
against the user's repositories and runs child Git processes hidden on Windows.

| Slice | Entry point | What it does | Evidence |
| --- | --- | --- | --- |
| 3.1 | `ra stress` | Builds eight hostile local Git fixtures and drives analysis/restoration over each, fingerprinting sources before and after | 8/8 cases passed; 851-branch case 862.4 s; no source mutated (`docs/STRESS_VALIDATION.md`) |
| 3.2 | `ra synthesize` | Pure report transform: groups unrecovered branches by shared changed paths and byte-equivalent content, excluding archive-gated branches | `tests/test_cross_branch_synthesis.py`; exercised on R206 bundles and the stress census reports |
| 3.3 | `ra series` | Applies a human-chosen branch order in a disposable clone, one commit per branch, optional check after every step, stops at first failure and keeps only the validated prefix | `tests/test_patch_series.py`; CLI exercised on a multi-branch fixture (4 patches, validated prefix retained) |
| 3.4 | `ra gate` | CI gate for a dossier: verifies every manifest digest and invariant, then re-derives the evidence from the live repository; exits 2 on any drift | `tests/test_ci_gate.py`; real dossier passed in 3.9 s; tampered exhibit and drifted repository both exited 2 |

## Boundaries preserved

- No slice pushes, merges, deletes or rewrites source.
- `ra synthesize` is a pure function of a report: no repository read, no Git process, no network.
- `ra series` works only in a temporary clone and removes it; the source is fingerprinted before and after.
- `ra gate` only reads. It fails closed on missing, extra or altered files, false invariants, or evidence that no longer re-derives.
- GitHub is not required. All four commands run against ordinary local Git repositories.

## Evidence refresh

Regenerating the qualification report on 2026-12-20 reproduced `QUALIFICATION_REPORT.md` and all four files under `docs/validation/` byte-for-byte (349 repositories, 336 succeeded, 13 failed closed, 8 case studies). After the 2026-12-22 publication sanitization of the two input JSONLs, regeneration again reproduces all 349 generated records and 8 case studies byte-for-byte and the same aggregate counts; only the input SHA-256 lines in `QUALIFICATION_REPORT.md` and `qualification_summary.json` change, because the inputs are now their pseudonymized publication forms.
