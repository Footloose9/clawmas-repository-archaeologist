"""Project reachable Git ancestry, not timestamps, into strict precedence."""
import os
import subprocess

def ancestry(repo):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
    def git(*args):
        return subprocess.check_output(["git","-c","core.fsmonitor=false","-C",str(repo),*args],env=env,text=True).strip()
    head=git("rev-parse","--verify","HEAD")
    if git("rev-parse","--is-shallow-repository")!="false":
        raise ValueError("shallow ancestry is incomplete")
    rows=[line.split() for line in git("rev-list","--parents",head).splitlines()]
    nodes=sorted({row[0] for row in rows})
    observations=[{"source":parent,"target":row[0],"relation":"precedes","evidence":"git-parent:"+row[0]+":"+parent} for row in rows for parent in row[1:]]
    if git("rev-parse","--verify","HEAD")!=head:
        raise ValueError("HEAD changed during investigation")
    return {"head":head,"nodes":nodes,"observations":observations}

def investigate(repo,analyze):
    packet=ancestry(repo)
    result=analyze(packet["nodes"],packet["observations"])
    return {"schema":"rara-temporal-lineage-v1","ancestry":packet,"reasoning":result,"source_mutation_authorized":False}
