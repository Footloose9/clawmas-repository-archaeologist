import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from inference_providers import invoke

class ProviderTests(unittest.TestCase):
    def test_independent_provider(self):
        config = dict(name="alternative", transport="fixture", endpoint="https://example.invalid/api",
                      credential_env="ALTERNATIVE_KEY", model="alternative-model")
        adapters = {"fixture": lambda provider, key, packet: {"accepted": key == "test" and packet == {}}}
        result = invoke(config, adapters, {}, {"ALTERNATIVE_KEY":"test"})
        self.assertTrue(result["result"]["accepted"])
        with self.assertRaises(ValueError):
            invoke(config, adapters, {}, {"OPENAI_API_KEY":"test"})
        with self.assertRaises(ValueError):
            invoke(dict(config, endpoint="http://example.invalid"), adapters, {}, {"ALTERNATIVE_KEY":"test"})
