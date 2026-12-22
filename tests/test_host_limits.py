import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Host-protection regression tests: bounded workers, bounded jobs, stale scratch cleanup."""
import argparse
import os
import tempfile
import time
import unittest
from pathlib import Path

import judge_console
import run_local_corpus

import winhide  # noqa: F401  (puts the hidden-subprocess helper on the import path)


class WorkerCapTests(unittest.TestCase):
    def test_accepts_bounded_counts(self):
        self.assertEqual(1, run_local_corpus.worker_count("1"))
        self.assertEqual(run_local_corpus.MAX_WORKERS, run_local_corpus.worker_count(str(run_local_corpus.MAX_WORKERS)))

    def test_rejects_zero_negative_and_above_cap(self):
        for bad in ("0", "-1", str(run_local_corpus.MAX_WORKERS + 1), "many"):
            with self.assertRaises(argparse.ArgumentTypeError):
                run_local_corpus.worker_count(bad)


class ConsoleLimitTests(unittest.TestCase):
    def test_one_analysis_slot(self):
        self.assertTrue(judge_console.RUN_SLOT.acquire(blocking=False))
        try:
            self.assertFalse(judge_console.RUN_SLOT.acquire(blocking=False))
        finally:
            judge_console.RUN_SLOT.release()

    def test_prune_stale_jobs_only_removes_old_console_dirs(self):
        root = Path(tempfile.mkdtemp(prefix="judge-console-test-root-"))
        old = root / "judge-console-old"
        fresh = root / "judge-console-fresh"
        other = root / "unrelated"
        for d in (old, fresh, other):
            d.mkdir()
        now = time.time()
        os.utime(old, (now - 2 * 86400, now - 2 * 86400))
        os.utime(other, (now - 2 * 86400, now - 2 * 86400))
        original = tempfile.gettempdir
        tempfile.gettempdir = lambda: str(root)
        try:
            removed = judge_console.prune_stale_jobs(max_age_seconds=86400)
        finally:
            tempfile.gettempdir = original
        self.assertEqual(1, removed)
        self.assertFalse(old.exists())
        self.assertTrue(fresh.exists())
        self.assertTrue(other.exists())


if __name__ == "__main__":
    unittest.main()
