"""Generate synthetic Git history and separate evaluator ground truth."""
import json
import os
import subprocess
from pathlib import Path

def generate(root,truth):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    env={**os.environ,"GIT_AUTHOR_NAME":"Fixture","GIT_AUTHOR_EMAIL":"fixture@example.invalid","GIT_COMMITTER_NAME":"Fixture","GIT_COMMITTER_EMAIL":"fixture@example.invalid","GIT_AUTHOR_DATE":"2020-01-01T00:00:00Z","GIT_COMMITTER_DATE":"2020-01-01T00:00:00Z"}
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args],env=env,text=True).strip()
    def commit(message):
        git("add","-A")
        git("commit","-m",message)
        return git("rev-parse","HEAD")
    git("init","-b","main")
    (root/"engine.py").write_text("def calculate(x):\n    return x + 1\n")
    (root/"consumer.py").write_text("from engine import calculate\n")
    original=commit("initial implementation")
    original_blob=git("rev-parse","HEAD:engine.py")
    git("mv","engine.py","renamed.py")
    (root/"consumer.py").write_text("from renamed import calculate\n")
    renamed=commit("rename implementation")
    (root/"parallel.py").write_text("def calculate(x):\n    return x - 1\n")
    parallel=commit("parallel implementation")
    parallel_blob=git("rev-parse","HEAD:parallel.py")
    git("rm","renamed.py")
    removed=commit("remove dependency target")
    record={"schema":"rara-history-fixture-v1","original":original,"renamed":renamed,"parallel":parallel,"head":removed,"original_blob":original_blob,"parallel_blob":parallel_blob,"expected":{"renamed_identity":True,"parallel_identity":False,"missing_target":"renamed.py","historical_source":renamed}}
    Path(truth).write_text(json.dumps(record,indent=2))
    return record

if __name__=="__main__":
    import sys
    generate(*sys.argv[1:])
