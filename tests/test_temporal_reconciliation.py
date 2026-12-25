import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from temporal_reconciliation import reconcile


class TemporalReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {"repository": "Owner/Repo", "baseline": "a"*40,
                          "candidate": "b"*40}
        self.heads = {"owner/repo": "c"*40}
        self.observation = dict(self.candidate, observed_head="c"*40,
                                disposition="already_integrated", evidence="PR 3")

    def run_case(self, observations):
        return reconcile([self.candidate], observations, self.heads)

    def test_current_observation(self):
        result = self.run_case([self.observation])
        self.assertEqual(result["summary"], {"already_integrated": 1})
        self.assertFalse(result["evidence_authenticated"])
        self.assertFalse(result["candidates"][0]["mutation_authorized"])

    def test_stale_observation(self):
        self.assertEqual(self.run_case([dict(self.observation, observed_head="d"*40)])
                         ["summary"], {"unknown": 1})

    def test_conflict(self):
        result = self.run_case([self.observation, dict(self.observation,
                               disposition="still_recoverable")])
        self.assertEqual(result["summary"], {"unknown": 1})
        self.assertEqual(result["candidates"][0]["reason"], "conflicting_observations")

    def test_different_candidate(self):
        self.assertEqual(self.run_case([dict(self.observation, candidate="e"*40)])
                         ["summary"], {"unknown": 1})

    def test_duplicate_candidate(self):
        with self.assertRaises(ValueError):
            reconcile([self.candidate, self.candidate], [], self.heads)

    def test_short_identity(self):
        with self.assertRaises(ValueError):
            reconcile([dict(self.candidate, candidate="abc")], [], self.heads)

    def test_missing_evidence(self):
        with self.assertRaises(ValueError):
            self.run_case([dict(self.observation, evidence="")])

    def test_order_independence(self):
        other = dict(self.observation, evidence="PR 4")
        self.assertEqual(self.run_case([other, self.observation]),
                         self.run_case([self.observation, other]))


if __name__ == "__main__":
    unittest.main()
