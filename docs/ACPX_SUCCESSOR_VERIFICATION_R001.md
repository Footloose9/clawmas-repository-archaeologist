# ACPX successor verification R001

Status: source-bound verification. No historical patch was replayed.

## Result

The current public fork `Footloose9/acpx` at `fc28377d34ad10c7e194625036d7e1ea2d7a1781` contains the code and regression tests from upstream successor PRs #1045 and #1124. The current upstream head is `8abf89b66e757bc1f7a89cfbbaed7e31c57d0a1b`.

| Evidence | Result |
| --- | --- |
| Historical candidate | `fix/acpx-1005-preserve-config-values` at `613e95c6` |
| Candidate relation | 2 commits ahead / 186 behind current fork main |
| Successor PR #1045 | merged as `3b4282d2` |
| Successor PR #1124 | merged as `a8f638a1` |
| Union of successor-changed files | 19 |
| Exact fork/upstream blob matches | 18 |
| Non-behavioral mismatch | `CHANGELOG.md` only |
| Current fork CI | run 52042793495 — success |
| Historical replay required | No |

All 18 code and regression-test files in the successor union are byte-identical between the current fork and current upstream. The old candidate is therefore superseded at the source level and should not be replayed.

## Dependency verification

The current fork remains independently installable through its existing public dependency surface:

- `package.json` — blob `435bb01fddf5d79b155321f6a8a47c7ab0044e8b`
- `pnpm-lock.yaml` — blob `f1a9b7a3b66762629678adb69a36616b0a89be9b`
- `pnpm-workspace.yaml` — blob `6fd85f339962bbd5c610d12972669020c06127cc`
- Runtime: Node `>=22.13.0`, pnpm `11.29.1`

The historical candidate changed no dependency manifest, so no dependency import or lockfile change is required.

## Limitation

This is source-blob identity plus native CI evidence. It is not a live ACP-agent execution test. The three other historical ACPX labels in the restoration ledger remain unresolved as public branch identities and are not silently treated as equivalent.
