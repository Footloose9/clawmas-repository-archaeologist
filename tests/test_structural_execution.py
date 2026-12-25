import unittest
from tools.structural_restoration import challenge
from tools.structural_execution import execute

class StructuralExecutionTests(unittest.TestCase):
    def test_tampered_challenge(self):
        p=challenge("a"*40,["a","b"],[])
        p["query"]["n"]=3
        with self.assertRaises(ValueError):
            execute(p,None,None,None)
    def test_conditional_claim(self):
        p=challenge("a"*40,["a","b"],[],["connected"])
        def query(n,r,f,assumptions):
            return {"status":"unsat" if f else "sat"}
        result=execute(p,query,lambda n,r,f,a,result:dict(result),lambda p:True)
        self.assertEqual(result["claims"][0]["status"],"necessary")
        self.assertFalse(result["historical_existence_established"])
        self.assertFalse(result["source_mutation_authorized"])
    def test_rejected_certificate(self):
        p=challenge("a"*40,["a","b"],[])
        with self.assertRaises(ValueError):
            execute(p,lambda *a,**k:{"status":"sat"},lambda *a:{},lambda p:False)
