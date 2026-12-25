import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from contribution_policy import discover

class Policy(unittest.TestCase):
    @patch("contribution_policy.subprocess.check_output")
    def test_guard_discovery(self,git):
        git.side_effect=[b"commit\n",b".gitignore\0tests/contribution_integrity.py\0.github/workflows/tests.yml\0"]
        result=discover(".", "a"*40)
        self.assertTrue(result["native_guard_present"])
        self.assertEqual(result["historical_admission"],"unknown")
        self.assertFalse(result["integration_authorized"])
        self.assertIn("evaluate_introduction_history",result["required_checks"])
    def test_symbolic_revision_rejected(self):
        with self.assertRaises(ValueError): discover(".","main")
