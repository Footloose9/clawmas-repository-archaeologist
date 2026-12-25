"""Read-only historical dependency discovery and separate fixture scoring."""
import ast
import json
import subprocess
from pathlib import Path

def investigate(repo):
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args],text=True).strip()
    head=git("rev-parse","HEAD")
    paths=set(git("ls-tree","-r","--name-only",head).splitlines())
    missing=[]
    for path in sorted(paths):
        if not path.endswith(".py"):
            continue
        tree=ast.parse(git("show",head+":"+path))
        for node in ast.walk(tree):
            if not isinstance(node,ast.ImportFrom) or node.level or not node.module:
                continue
            target=node.module.replace(".","/")+".py"
            if target in paths:
                continue
            candidates=[]
            for rev in git("rev-list",head).splitlines():
                if target in git("ls-tree","-r","--name-only",rev).splitlines():
                    candidates.append({"revision":rev,"blob":git("rev-parse",rev+":"+target)})
            if candidates:
                missing.append({"consumer":path,"target":target,"candidates":candidates})
    return {"head":head,"missing":missing,"source_mutation_authorized":False}

def evaluate(result,truth):
    expected=truth["expected"]
    candidates=[c for m in result["missing"] if m["target"]==expected["missing_target"] for c in m["candidates"]]
    return {"head_match":result["head"]==truth["head"],"historical_target_recovered":any(c["revision"]==expected["historical_source"] and c["blob"]==truth["original_blob"] for c in candidates),"parallel_blob_excluded":all(c["blob"]!=truth["parallel_blob"] for c in candidates),"mutation_authorized":result["source_mutation_authorized"]}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["investigate","evaluate"])
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--truth")
    a=p.parse_args()
    if a.mode=="investigate":
        result=investigate(a.source)
    else:
        result=evaluate(json.loads(Path(a.source).read_text()),json.loads(Path(a.truth).read_text()))
    Path(a.output).write_text(json.dumps(result,indent=2))
    if a.mode=="evaluate":
        raise SystemExit(int(not(result["head_match"] and result["historical_target_recovered"] and result["parallel_blob_excluded"] and not result["mutation_authorized"])))
