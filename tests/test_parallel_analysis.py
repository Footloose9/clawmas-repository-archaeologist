"""Concurrency regressions for analyses sharing one Python interpreter."""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import archaeologist
from test_archaeologist_adversarial import git


class ParallelAnalysisTests(unittest.TestCase):
    def _make_repo(self, root, name):
        repo = root / name
        repo.mkdir()
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Clawmas Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        (repo / "base.txt").write_text(name + "\n", encoding="utf-8")
        git(repo, "add", ".")
        git(repo, "commit", "-m", "initial")
        return repo

    def test_concurrent_analyses_keep_their_own_catfile(self):
        """Each thread must see the cat-file process opened by its own analyze call."""
        with tempfile.TemporaryDirectory(prefix="clawmas-parallel-") as temp:
            root = Path(temp)
            repos = [self._make_repo(root, "one"), self._make_repo(root, "two")]
            barrier = Barrier(2)

            def probe(repo, baseline, cat):
                barrier.wait(timeout=15)
                current = getattr(archaeologist._CURRENT_CAT, "cat", None)
                return current is cat

            with patch.object(archaeologist, "_analyze_batched", probe):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(archaeologist.analyze, repos))

            self.assertEqual(results, [True, True])


if __name__ == "__main__":
    unittest.main()
