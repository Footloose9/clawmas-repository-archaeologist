# Hostile-corpus stress validation

`ra stress` builds eight disposable Git repositories on the local disk and
drives the read-only analysis/restoration workflow over each one. Fixtures are
created with local Git only; no network access is used. Each source repository
is fingerprinted before and after the attempt.

## Measured result (development laptop, Windows 11)

All eight cases passed. The slow case was run alone; the seven fast cases were
run together through `ra stress`.

| Case | Outcome | Seconds |
| --- | --- | ---: |
| `spaces_unicode_path` | analyzed+restored | 17.2 |
| `detached_head` | analyzed+restored | 17.9 |
| `shallow_object_store` | analyzed | 13.6 |
| `broken_linked_worktree` | failed_closed (source unmutated) | 1.7 |
| `bare_repository` | skipped | 0.2 |
| `empty_repository` | skipped | 0.2 |
| `binary_blob_restoration` | analyzed+restored | 23.2 |
| `many_branches_851` | analyzed (source unmutated, 851 branches) | 862.4 |

No case mutated its source repository. Total wall time for the default corpus
is about 16 minutes, almost all of it the 851-branch fixture.

## Scale ceiling observed

The 851-branch case initially had a 900-second per-case ceiling and finished
with only 38 seconds of headroom. Branch-by-branch analysis launches several
Git processes per branch and is repeated during verification, so cost grows
roughly linearly with branch count in process-launch overhead. The fixture
builder now records a 1,800-second ceiling for the scale fixture. The CLI no
longer overrides per-case ceilings unless `--timeout` or `--restore-timeout`
is explicitly supplied.

## Reproduce

```
python tools/ra_cli.py stress --work-dir C:/scratch/ra-stress --out C:/scratch/ra-stress-out
```

The command builds the corpus when `manifest.json` is absent. Use
`--only CASE ...` to run a subset. Results are in `stress_report.json` and
`stress_records.jsonl` under the output directory.
