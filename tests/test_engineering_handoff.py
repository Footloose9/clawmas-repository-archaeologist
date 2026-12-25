import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from engineering_handoff import handoffs

class HandoffTests(unittest.TestCase):
    def test_recoverable_only(self):
        row = dict(repository="Footloose9/acpx", baseline="a"*40, candidate="b"*40,
                   observed_head="c"*40, disposition="still_recoverable", evidence=[{"reference":"fixture"}])
        report = {"schema":"repository-archaeologist.temporal-reconciliation.v1","candidates":[row,dict(row,disposition="superseded")]}
        result = handoffs(report)["proposals"]
        self.assertEqual(len(result),1)
        self.assertFalse(result[0]["source_mutation_authorized"])
        self.assertEqual(result[0]["target_revision"],"c"*40)
        row["observed_head"]="d"*40
        self.assertNotEqual(handoffs(report)["proposals"][0]["work_key"],result[0]["work_key"])
        row["evidence"]=[]
        with self.assertRaises(ValueError):
            handoffs(report)

if __name__ == "__main__":
    unittest.main()
