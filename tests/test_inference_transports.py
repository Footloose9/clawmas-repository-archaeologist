import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from inference_providers import Provider
from inference_transports import responses, chat_completions

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.provider = Provider("fixture", "fixture", "https://example.invalid/api", "KEY", "model")

    @patch("inference_transports.post")
    def test_responses(self, post):
        post.return_value = {"status":"completed","output":[{"type":"reasoning","encrypted_content":"omit"},{"type":"message","content":[{"type":"output_text","text":"advice"}]}]}
        self.assertEqual(responses(self.provider,"fixture",{})["text"],"advice")
        post.return_value = {"status":"incomplete"}
        with self.assertRaises(ValueError):
            responses(self.provider,"fixture",{})

    @patch("inference_transports.post")
    def test_chat(self, post):
        post.return_value = {"choices":[{"finish_reason":"stop","message":{"content":"advice"}}],"usage":{"prompt_tokens":2,"completion_tokens":3,"total_tokens":5}}
        self.assertEqual(chat_completions(self.provider,"fixture",{})["usage"]["total_tokens"],5)
        post.return_value["choices"][0]["finish_reason"]="length"
        with self.assertRaises(ValueError):
            chat_completions(self.provider,"fixture",{})
