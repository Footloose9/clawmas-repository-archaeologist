import json
import unittest
from pathlib import Path

from tools.validate_portfolio_restoration_priority import validate


class PortfolioRestorationPriorityTests(unittest.TestCase):
    def test_public_register_is_revision_bound_and_dependency_aware(self):
        path = Path(__file__).parents[1] / "research" / "portfolio-restoration-priority-r001.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        result = validate(document)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["candidate_count"], 7)
        self.assertEqual(result["available_public_refs"], 4)
        self.assertEqual(result["unresolved_historical_labels"], 3)

    def test_validator_rejects_fabricated_live_identity(self):
        path = Path(__file__).parents[1] / "research" / "portfolio-restoration-priority-r001.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["candidates"][0]["candidate_head"] = "not-a-sha"
        with self.assertRaises(ValueError):
            validate(document)


    def test_validator_rejects_current_head_drift(self):
        path = Path(__file__).parents[1] / "research" / "portfolio-restoration-priority-r001.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["current_reconciliation"]["current_heads"]["Footloose9/acpx"] = "0" * 40
        with self.assertRaises(ValueError):
            validate(document)

    def test_validator_rejects_replay_disposition(self):
        path = Path(__file__).parents[1] / "research" / "portfolio-restoration-priority-r001.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["current_reconciliation"]["candidates"][0]["disposition"] = "restoration_candidate"
        with self.assertRaises(ValueError):
            validate(document)
