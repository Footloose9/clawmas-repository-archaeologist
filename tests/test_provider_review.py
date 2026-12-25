import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from provider_review import review

class ReviewTests(unittest.TestCase):
    @patch("provider_review.approve", side_effect=lambda packet: packet)
    @patch("provider_review.invoke")
    def test_binding(self, invoke, approve):
        config = dict(name="fixture", endpoint="https://example.invalid/api",
                      credential_env="FIXTURE_KEY", transport="chat_completions", model="fixture")
        binding = ("fixture", config["endpoint"], "FIXTURE_KEY", "chat_completions")
        with self.assertRaises(ValueError):
            review({}, config, [])
        invoke.assert_not_called()
        invoke.return_value = dict(provider="fixture", transport="chat_completions",
            requested_model="fixture", result=dict(reported_model="fixture", response_id="id",
            usage=dict(input_tokens=2, output_tokens=3, total_tokens=5), text="advice"))
        result = review({}, config, [binding])
        self.assertEqual(result["usage"]["total_tokens"], 5)
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["evidence_authenticated"])
        self.assertEqual(result["provider"], "fixture")
