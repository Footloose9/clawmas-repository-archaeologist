import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from provider_request_identity import identities, reusable

class IdentityTests(unittest.TestCase):
    def test_provider_separation(self):
        config = dict(name="one", endpoint="https://example.invalid/api", transport="chat_completions", model="same")
        a = identities({}, config)
        b = identities({}, dict(config, name="two"))
        self.assertEqual(a["packet_sha256"], b["packet_sha256"])
        self.assertNotEqual(a["review_key"], b["review_key"])
        self.assertEqual(reusable({}, [dict(a, status="completed"), dict(b, status="incomplete")]), [a["review_key"]])
        self.assertEqual(reusable({"changed":True}, [dict(a, status="completed")]), [])
