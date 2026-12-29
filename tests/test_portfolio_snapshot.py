import copy
import json
import unittest
from pathlib import Path

from tools.check_portfolio_snapshot import compare


class PortfolioSnapshotFreshnessTests(unittest.TestCase):
    def _document(self):
        path = Path(__file__).parents[1] / "research" / "portfolio-restoration-priority-r001.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_matching_heads_are_fresh(self):
        document = self._document()
        heads = document["current_reconciliation"]["current_heads"]
        result = compare(document, heads)
        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["mismatches"], [])

    def test_any_head_drift_is_stale(self):
        document = self._document()
        heads = copy.deepcopy(document["current_reconciliation"]["current_heads"])
        repository = "Footloose9/acpx"
        heads[repository] = "0" * 40
        result = compare(document, heads)
        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["mismatches"][0]["repository"], repository)

    def test_repository_set_must_match(self):
        document = self._document()
        heads = copy.deepcopy(document["current_reconciliation"]["current_heads"])
        del heads["Footloose9/acpx"]
        with self.assertRaises(ValueError):
            compare(document, heads)

    def test_observed_heads_must_be_full_sha1(self):
        document = self._document()
        heads = copy.deepcopy(document["current_reconciliation"]["current_heads"])
        heads["Footloose9/acpx"] = "not-a-sha"
        with self.assertRaises(ValueError):
            compare(document, heads)
