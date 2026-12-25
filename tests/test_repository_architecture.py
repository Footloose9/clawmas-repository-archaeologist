import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from repository_architecture import compare


class ArchitectureTests(unittest.TestCase):
    def graph(self, nodes, edges=()):
        return {"revision": "a"*40, "nodes": [
            {"id": name, "kind": kind, "evidence": name+".py"} for name, kind in nodes],
            "edges": [dict(source=s, target=t, relation=r) for s,t,r in edges]}

    def test_delta(self):
        old = self.graph([("a","module"),("b","module")], [("a","b","imports")])
        new = self.graph([("a","service"),("c","module")], [("a","c","calls")])
        result = compare(old,new)
        self.assertEqual(result["added_components"][0]["id"],"c")
        self.assertEqual(result["removed_components"][0]["id"],"b")
        self.assertEqual(result["changed_components"][0]["after"]["kind"],"service")
        self.assertEqual(len(result["added_relationships"]),1)
        self.assertEqual(len(result["removed_relationships"]),1)
        self.assertTrue(result["recommendation_only"])

    def test_dangling_edge(self):
        with self.assertRaises(ValueError):
            compare(self.graph([("a","module")],[("a","b","imports")]),self.graph([]))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            compare(self.graph([("a","module"),("a","module")]),self.graph([]))

    def test_order(self):
        a = self.graph([("a","module"),("b","module")])
        b = self.graph([("b","module"),("a","module")])
        self.assertEqual(compare(a,b),compare(b,a))


if __name__ == "__main__":
    unittest.main()
