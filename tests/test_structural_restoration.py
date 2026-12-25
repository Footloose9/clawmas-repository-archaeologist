import unittest
from tools.structural_restoration import challenge

class StructuralRestorationTests(unittest.TestCase):
    def test_projection(self):
        p=challenge("a"*40,["c","b","a"],[{"nodes":["b","a"],"state":"present","evidence":"blob:1"}])
        self.assertEqual(p["query"]["required"],[(0,1)])
        self.assertEqual(p["query"]["forbidden"],[])
        self.assertFalse(p["source_mutation_authorized"])
    def test_conflict(self):
        p=challenge("a"*40,["a","b"],[{"nodes":["a","b"],"state":s,"evidence":s} for s in ["present","absent"]])
        self.assertEqual(p["query"]["required"],p["query"]["forbidden"])
    def test_unknown(self):
        with self.assertRaises(ValueError):
            challenge("a"*40,["a","b"],[{"nodes":["a","b"],"state":"unknown","evidence":"missing"}])
