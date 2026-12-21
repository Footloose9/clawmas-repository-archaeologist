# Increment 4 validation: clean-clone concurrency repair

The submission package is not finished until it works from a fresh clone. A
read-only clone of the public repository at `cf99137` was tested before any
further packaging work.

## Defect found

The Linux full suite from that clean clone ran 141 tests and failed once:

```text
ERROR: test_competing_publishers_one_commit_marker
subprocess.CalledProcessError: Command '[git -C /tmp/... cat-file blob ...]'
returned non-zero exit status 128
Ran 141 tests in 52.031s
FAILED (errors=1, skipped=3)
```

Root cause: `tools/archaeologist.py` kept the active batched `git cat-file`
process in a module-global (`_CURRENT_CAT`). Two analyses running concurrently
in the same interpreter could observe that global, and one could keep using a
process the other thread had just closed. The single-analysis path was
unaffected, which is why earlier runs passed.

## Repair

- `_CURRENT_CAT` is now `threading.local()`. Each `analyze()` call stores and
  restores its own cat-file process on its current thread.
- `tests/test_parallel_analysis.py` adds a deterministic regression: two
  analyses enter through a barrier and assert each thread sees its own
  cat-file process. The same test fails on clone `cf99137` (`[False, False]`)
  and passes with the repair.

## Verification

- Fixed working tree, Linux: `Ran 142 tests in 59.707s`, `OK (skipped=3)`.
- The repository remains GitHub-agnostic: the defect and the test exercise
  ordinary local Git repositories only, and no network or GitHub metadata is
  used by the product path.
- No source repository is modified by the analysis path; the regression uses
  a temporary synthetic fixture only.
