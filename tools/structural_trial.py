"""Hosted synthetic structural trials, not historical existence claims."""
import json
import subprocess
import sys
from pathlib import Path
from tools.structural_restoration import challenge
from tools.structural_execution import execute

REVISION="f83f6eb24fe3d1d66917feed80e05f44158ddecf"

def main(source,output):
    if subprocess.check_output(["git","-C",source,"rev-parse","HEAD"],text=True).strip()!=REVISION:
        raise ValueError("unexpected Scientia revision")
    sys.path.insert(0,str(Path(source).resolve()))
    from examples.constraint_registry import default_registry
    from examples.proof_certificate import issue,validate
    from examples.reasoning_store import identity
    registry=default_registry()
    cases=[
        ("missing_bridge",["a","b","c"],[("a","b","present"),("a","c","absent")],["connected"],"sat",{("b","c"):"necessary"}),
        ("ambiguous",["a","b","c"],[("a","b","present")],["connected"],"sat",{("a","c"):"ambiguous",("b","c"):"ambiguous"}),
        ("contradiction",["a","b"],[("a","b","present"),("a","b","absent")],[],"unsat",{}),
        ("cycle_exclusion",["a","b","c"],[("a","b","present"),("b","c","present")],["acyclic"],"sat",{("a","c"):"impossible"}),
    ]
    records=[]
    for name,nodes,obs,a,base,expected in cases:
        packet=challenge("a"*40,nodes,[{"nodes":[x,y],"state":s,"evidence":"synthetic:"+name+":"+str(i)} for i,(x,y,s) in enumerate(obs)],a)
        def bound_issue(n,r,f,a,result):
            certificate=issue(n,r,f,a,result)
            key,_=identity(n,r,f,a)
            if not validate(certificate,key):
                raise ValueError("premise mismatch")
            return certificate
        result=execute(packet,registry.query,bound_issue,validate)
        actual={tuple(c["nodes"]):c["status"] for c in result["claims"]}
        passed=result["base"]["status"]==base and actual==expected and not result["historical_existence_established"] and not result["source_mutation_authorized"]
        records.append({"case":name,"passed":passed,"challenge":packet,"result":result})
    Path(output).write_text(json.dumps({"scientia_revision":REVISION,"records":records},indent=2))
    return int(not all(r["passed"] for r in records))

if __name__=="__main__":
    raise SystemExit(main(*sys.argv[1:]))
