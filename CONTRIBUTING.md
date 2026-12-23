# Contributing

RaRa is a local, read-only archaeology tool. Contributions that add automatic merging, deleting, pruning, resetting, rewriting, or other mutation to the audited source are out of scope. The core invariant is the separation of evidence, recommendation, and human authority.

## Reporting

- **Bugs:** open an issue with the command, input shape, expected and actual behaviour, environment, and a minimal reproduction. Redact absolute local paths, credentials, and private repository contents before posting.
- **Security:** use a GitHub private security advisory or the private reporting path in `SECURITY.md`. Do not open a public issue with exploit details. Include the affected command, a minimal reproduction, and the observed impact; do not include private data.
- **Evidence corrections:** include the dossier or report path, the commit or command, and why the record is wrong. Prefer synthetic fixtures and sanitized excerpts.

## Development

- Python 3.10+ with the standard library and a local `git` executable. There is no third-party runtime dependency.
- Run the suite with `python -m unittest discover -s tests -v`. Linux skips confinement checks that require the host sandbox; Windows skips Windows-only path checks.
- Behaviour fixes need a regression test. Keep fixtures synthetic and deterministic. Stress tests should be clearly labeled and avoid private corpora.
- Keep the read-only boundary: no automatic merge, delete, prune, reset, rewrite, or push to the audited source. Trial merges happen only in a disposable clone; the source fingerprint must be unchanged.
- Do not commit credentials, private prompts, private conversations, personal paths, or unreviewed raw traces. Redact as documented in `docs/RECEIPT_TRANSPARENCY.md` and `SECURITY.md`.
- Use evidence classes consistently: observed, reproduced, derived, proposed, or unknown. Do not upgrade a receipt gap into an attestation.

## Review

Review is manual and by the maintainer; there is no automatic merge. A pull request should state its scope, the evidence class, the tests added or run, and any limit or non-claim. A green suite is not a security, legal, or production-readiness certification. Maintainers may decline changes that widen authority or add irreversible behaviour.

By contributing, you agree that your contribution is licensed under the MIT licence in `LICENSE`.