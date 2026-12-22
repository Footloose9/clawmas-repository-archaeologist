# Security policy

Repository Archaeologist is a local, read-only analysis tool. It reads a Git repository, clones it into a disposable scratch directory for trial merges, and writes reports, patches, and an offline exhibit. It never pushes, fetches, resets, or edits the source repository.

## Supported versions

Only the latest `v1.x` release receives fixes.

## Reporting a vulnerability

Open a private GitHub security advisory on this repository, or email the maintainer listed in the commit metadata. Please include the affected command, a minimal reproduction, and the observed impact. Do not include private repository contents or credentials. We aim to acknowledge reports within three days.

## Security model and limits

- **Read-only source.** Analysis commands take a source path only to read Git objects; `restoration_architect.py` performs trial merges in a temporary clone. The fingerprint before and after analysis must match, and that invariant is checked by `ci_gate.py` and by the bundled tests.
- **No network.** The analysis path uses only the local `git` executable and the Python standard library. The judge console binds to loopback only, rejects non-loopback `Host` and cross-origin `Origin` headers, sends no permissive CORS headers, and serves the UI with a restrictive Content-Security-Policy.
- **Evidence is untrusted input.** Bundles and synthesis files are validated and re-derived from live Git objects rather than trusted; hash-chain integrity is treated as distinct from provenance.
- **Git configuration is pinned** for every Git subprocess (`GIT_CONFIG_NOSYSTEM=1`, `GIT_ATTR_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, `GIT_NO_REPLACE_OBJECTS=1`, `GIT_NO_LAZY_FETCH=1`, `GIT_OPTIONAL_LOCKS=0`, `core.autocrlf=false`, `core.fsmonitor=false`, `core.untrackedCache=false`); trial-merge helpers also isolate the global Git config and drop inherited `GIT_*` variables.
- **Not a sandbox.** Git may still run repository-configured filters or hooks during checkout/diff, and the tool does not drop privileges. Do not analyse repositories you would not run `git` against yourself.
- **Judge console is single-user.** It is intended for a local judge. It has no authentication because it binds to loopback only; do not expose it through a proxy or tunnel.
- **No secrets.** The tool never needs credentials and must not be given any. Qualification and corpus reports apply redaction rules that omit absolute local paths and personal data from public artefacts. Dossier output is not redacted in this way: `manifest.json` records the analysed repository's absolute root, so review a dossier before publishing it.

## Dependency surface

Runtime dependencies: Python 3.10+ standard library only, plus a local `git` executable. There is no package install step beyond the optional `pip install -e .` for the `ra`/`rara` console scripts.
