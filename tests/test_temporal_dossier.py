import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import temporal_dossier


class TemporalDossierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "restoration/patches").mkdir(parents=True)
        self.patch = self.root / "restoration/patches/a.patch"
        self.patch.write_bytes(b"example patch")
        self.entry = {"disposition": "restoration_candidate", "head": "b"*40,
                      "branch": "feature/a", "patch": "patches/a.patch"}
        self.plan = {"archaeology": {"baseline_head": "a"*40},
                     "entries": [self.entry]}
        self.write_plan()
        # Isolate adapter tests from the existing gate's separate test suite.
        for name in ("check_manifest", "check_invariants"):
            mock = patch.object(temporal_dossier.ci_gate, name, return_value=[])
            mock.start()
            self.addCleanup(mock.stop)

    def write_plan(self):
        raw = json.dumps(self.plan).encode()
        (self.root / "restoration/manifest.json").write_bytes(raw)
        manifest = {"restoration": {"manifest": "restoration/manifest.json",
                    "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                    "patches": [{"path": "restoration/patches/a.patch",
                                 "sha256": hashlib.sha256(self.patch.read_bytes()).hexdigest()}]}}
        (self.root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def inventory(self):
        return temporal_dossier.inventory(self.root, "owner/repo")

    def test_inventory(self):
        result = self.inventory()
        self.assertEqual(result["candidates"][0]["candidate"], "b"*40)
        self.assertFalse(result["live_rederived"])
        self.assertFalse(result["evidence_authenticated"])

    def test_patch_tampering(self):
        self.patch.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.inventory()

    def test_manifest_tampering(self):
        (self.root / "restoration/manifest.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.inventory()

    def test_duplicate(self):
        self.plan["entries"].append(dict(self.entry))
        self.write_plan()
        with self.assertRaises(ValueError):
            self.inventory()

    def test_traversal(self):
        self.entry["patch"] = "patches/../a.patch"
        self.write_plan()
        with self.assertRaises(ValueError):
            self.inventory()

    def test_gate_rejection(self):
        temporal_dossier.ci_gate.check_manifest.return_value = ["bad inventory"]
        with self.assertRaises(ValueError):
            self.inventory()

    def test_non_candidate(self):
        self.entry["disposition"] = "archive_no_restoration"
        self.write_plan()
        self.assertEqual(self.inventory()["candidates"], [])


if __name__ == "__main__":
    unittest.main()
