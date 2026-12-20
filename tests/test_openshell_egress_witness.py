"""Offline tests of the policy witness; no real HTTP requests."""
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from openshell_egress_witness import run


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class FakeOpener:
    def __init__(self, deny_status=403):
        self.paths = []
        self.deny_status = deny_status

    def open(self, request, timeout):
        self.paths.append(request.full_url)
        if request.full_url.endswith("/v1/models"):
            return FakeResponse()
        raise HTTPError(request.full_url, self.deny_status, "Blocked", {}, None)


class OpenShellWitnessTests(unittest.TestCase):
    def test_only_metadata_gets_and_allow_deny_status(self):
        opener = FakeOpener()
        output = run("http://192.168.65.254:11434", opener=opener)
        self.assertTrue(output["expected_allow"])
        self.assertTrue(output["expected_deny"])
        self.assertEqual(len(opener.paths), 2)
        self.assertTrue(opener.paths[0].endswith("/v1/models"))
        self.assertTrue(opener.paths[1].endswith("/api/tags"))

    def test_wrong_denial_is_not_reported_as_enforcement(self):
        output = run(opener=FakeOpener(200))
        self.assertTrue(output["expected_allow"])
        self.assertFalse(output["expected_deny"])


if __name__ == "__main__":
    unittest.main()
