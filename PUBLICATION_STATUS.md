# Publication Status

Status: adapter-ready; working declaration, not a certification.

## Repository identity

- Repository: Footloose9/clawmas-repository-archaeologist
- Reviewed state: code **`6151b17ca580923cc6604a9a2ff0fee8352f501a`** on public `main` (2026-12-23), integrating the structured/legacy fingerprint gate fix and evidence-escaping hardening on top of `9256bb6` (inert Markdown rendering for untrusted restoration evidence names) and `88fc715` (`b514f23` plus a CI-only fixture identity fix), downstream of release 1.0.0
- Current suite: **211 tests, OK, 3 skipped, RC=0** (842.755 s); CI run **51247306142** (`Archaeology reproducibility`) passed on `6151b17`
- Live DEV post (`5331792`) cites `6151b17` / 211 tests and discloses the 4:57 video's older on-screen `cf99137` / 141-test snapshot; see `docs/R240_SUBMISSION_RECONCILIATION.md`. Documentation-only commits after `6151b17` do not change code or tests.
- Suite role: read-only repository archaeology benchmark and evidence producer
- Lineage: original
- Canonicality: public-research

## Scope and evidence

This repository retains its existing domain-specific declaration and documentation. The machine-readable profile binds this repository to the shared suite contract without changing its domain behavior.

- Evidence classes: observed, reproduced, derived, proposed, unknown
- Reproducible commands:
  - python -m unittest discover -s tests -v

## Public/private boundary

Public artifacts are limited to declared source, documentation, synthetic fixtures, and sanitized reports. Do not publish credentials, private prompts, private conversations, wallet material, unrestricted endpoints, or unreviewed raw traces.

## Side effects

Declared policy: read-only.

Any network, device, filesystem, account, or external-state effect must be declared by the relevant artifact or workflow. Evidence does not grant authority to mutate external state.

## Licensing and attribution

- SPDX expression: MIT
- License review: root `LICENSE` (MIT, Copyright (c) 2026 Footloose9) directly observed; `conformance-profile.json` declares `MIT`.
- Preserve upstream notices and review benchmark-data terms separately from source-code licensing.

## Limitations

- Evidence recommendations do not authorize merge, delete, prune, restore, or publish operations.
- Public scale results are aggregate and exclude private corpus identity and content.

This record does not certify correctness, security, legal validity, interoperability, authority, or production readiness.
