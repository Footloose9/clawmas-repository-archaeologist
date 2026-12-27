import json
import unittest
from pathlib import Path

from tools.validate_acpx_successor_verification import validate


class ACPXSuccessorVerificationTests(unittest.TestCase):
    def test_record_is_verified(self):
        path = Path(__file__).parents[1] / "research" / "acpx-successor-verification-r001.json"
        result = validate(json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["files"], 19)

    def test_changelog_is_the_only_non_behavioral_difference(self):
        path = Path(__file__).parents[1] / "research" / "acpx-successor-verification-r001.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        mismatches = [row["path"] for row in document["source_equivalence"]["files"] if not row["equal"]]
        self.assertEqual(mismatches, ["CHANGELOG.md"])
