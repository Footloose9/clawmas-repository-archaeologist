# Process hardening review

Scope: host load, child-process reaping, and hidden execution across the
Repository Archaeologist tools and tests. This is a review of the process
boundary, not a claim of broad benchmark throughput.

## Findings and changes

| Risk found | Control added |
| --- | --- |
| Child console windows flashed for every Git/Python subprocess | One stdlib helper (`tools/winhide.py`) spawns children with `CREATE_NO_WINDOW` and `STARTF_USESHOWWINDOW`; all tools and tests call it instead of bare `subprocess` |
| A timed-out or crashed parent left helper processes behind | Each hidden child is assigned to a Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; timeout and parent exit close the job and terminate the tree |
| Corpus runner could be told to start unbounded workers | `MAX_WORKERS = 8` hard ceiling; defaults 2 corpus workers / 4 scan workers; argparse rejects counts outside 1..8 |
| Judge console could run several analysis jobs at once | `RUN_SLOT` semaphore allows one analysis job per console; per-job `op_lock` rejects overlapping verify/restore/forge operations on the same job; outer run watchdog bounds hangs |
| Repeated console use left scratch directories behind | Startup pruning removes `judge-console-*` scratch directories older than 24 hours |

## Measured verification (2026-12-20)

- `tests/test_host_limits.py`: 4 passed (worker ceiling, single run slot, stale-scratch pruning).
- `tests/test_winhide.py`: passed in the 19-test host/tooling group.
- Tooling group (`test_winhide`, `test_judge_console`, `test_judge_ground_truth`, `test_local_repositories`, `test_ra_cli`): 19 passed in 14.32 s.
- Core suite group: 50 passed, 3 skipped in 227.73 s.
- Adversarial and egress witness tests: 4 passed in 4.39 s.
- Atomic bundle tests: 13 passed, 3 subtests passed in 144.94 s.
- Render evidence brief tests: 2 passed in 27.58 s.
- Rederivation tests: 2 passed in 32.05 s.
- Whole suite in one hidden background process: 99 passed, 3 skipped, 6 subtests passed in 506.55 s; one transient `git clone --depth 1 file://` failure in `test_shallow_history_partial_census` (exit 128) did not reproduce: the module passed 18/18 in 35.26 s and the combined adversarial + object-identity pair passed 20/20 in 37.9 s.
- `uv build --offline`: built sdist and wheel; wheel installed offline into a fresh venv and `ra.exe analyze` completed analysis, verification, and exhibit steps.

## Boundary

Children remain tied to the process that launched them and are reaped when
that execution ends. A detached long-lived service is intentionally separate
from these controls: the judge console itself is a local HTTP process that can
stay running while hidden children run beneath it. No GitHub access, external
network request, or automatic source mutation is introduced by this hardening.
