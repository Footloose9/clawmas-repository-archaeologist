import json
import subprocess
import sys
from pathlib import Path
from tools.temporal_lineage import investigate

REV="3b7a88a437113acc33450e05287d8fafa3ad50cf"

def main(source,repo,output):
    if subprocess.check_output(["git","-C",source,"rev-parse","HEAD"],text=True).strip()!=REV:
        raise ValueError("unexpected reasoning revision")
    sys.path.insert(0,str(Path(source).resolve()))
    from examples.typed_temporal import analyze
    result=investigate(repo,analyze)
    actual={(x["source"],x["target"]) for x in result["reasoning"]["conditional_precedence"]}
    nodes=result["ancestry"]["nodes"]
    expected=set()
    for a in nodes:
        for b in nodes:
            if a!=b:
                p=subprocess.run(["git","-C",repo,"merge-base","--is-ancestor",a,b])
                if p.returncode not in (0,1):
                    raise RuntimeError("Git ancestry oracle failed")
                if p.returncode==0:
                    expected.add((a,b))
    passed=actual==expected and result["reasoning"]["precedence_consistent"]
    Path(output).write_text(json.dumps({"revision":REV,"passed":passed,"result":result,"false_positive":len(actual-expected),"false_negative":len(expected-actual)},indent=2))
    return int(not passed)

if __name__=="__main__":
    raise SystemExit(main(*sys.argv[1:]))
