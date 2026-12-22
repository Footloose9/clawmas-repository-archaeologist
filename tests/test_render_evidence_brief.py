import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

"""Acceptance checks for the offline, source-verified competition exhibit."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import winhide
from generate_fixture import create
from recoverable_run import run, committed_bundle_path
from render_evidence_brief import render, main


class EvidenceExhibitTests(unittest.TestCase):
    def test_verified_exhibit_matches_known_branch_scenarios(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-brief-") as temp:
            root = Path(temp)
            repo = root / "repo"
            bundle = root / "evidence"
            create(repo)
            receipt = run(repo, bundle)
            html = render(repo, bundle)
            self.assertIn(receipt["sha256"], html)
            for name in ("feature-search", "feature-conflict",
                         "feature-duplicate", "feature-alternate"):
                self.assertIn(name, html)
            self.assertIn("MANUAL_REVIEW_OF_UNMERGED_HISTORY", html)
            self.assertIn("AUTOMATIC MUTATIONS", html)
            self.assertIn("not attested", html)
            self.assertNotIn("<script", html)
            self.assertNotIn("http://", html)
            self.assertNotIn("https://", html)
            self.assertEqual("", winhide.run(
                ["git", "-C", str(repo), "status", "--porcelain"],
                capture_output=True, text=True, check=True).stdout.strip())

    def test_tampered_evidence_rejected_before_render(self):
        with tempfile.TemporaryDirectory(prefix="clawmas-brief-") as temp:
            root = Path(temp)
            repo = root / "repo"
            bundle = root / "evidence"
            create(repo)
            run(repo, bundle)
            stage = committed_bundle_path(bundle)
            source = stage / "report.json"
            source.write_bytes(source.read_bytes() + b"tampered")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                render(repo, bundle)


if __name__ == "__main__":
    unittest.main()
