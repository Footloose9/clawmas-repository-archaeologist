"""Advisory structural analysis using an explicitly supplied Scientia engine."""
import hashlib
import json
from .structural_restoration import challenge

def execute(packet,query,issue,validate):
    observations=[{"nodes":[packet["nodes"][i] for i in e["edge"]],"state":e["state"],"evidence":e["evidence"]} for e in packet["evidence"]]
    canonical=challenge(packet["revision"],packet["nodes"],observations,packet["query"]["assumptions"])
    def encode(p):
        return json.dumps(p,sort_keys=True,separators=(",",":"))
    if encode(canonical)!=encode(packet):
        raise ValueError("challenge integrity failure")
    p=canonical["query"]
    n,r,f,a=p["n"],p["required"],p["forbidden"],p["assumptions"]
    def prove(required,forbidden):
        result=query(n,required,forbidden,assumptions=a)
        if result["status"] not in ("sat","unsat"):
            return {"status":"unknown"}
        certificate=issue(n,required,forbidden,a,result)
        if not validate(certificate):
            raise ValueError("certificate rejected")
        return {"status":result["status"],"certificate":certificate}
    base=prove(r,f)
    claims=[]
    if base["status"]=="sat":
        known=set(map(tuple,r+f))
        for i in range(n):
            for j in range(i+1,n):
                if (i,j) in known:
                    continue
                yes=prove(r+[(i,j)],f)
                no=prove(r,f+[(i,j)])
                status={("sat","unsat"):"necessary",("unsat","sat"):"impossible",("sat","sat"):"ambiguous"}.get((yes["status"],no["status"]),"unresolved")
                claims.append({"nodes":[canonical["nodes"][i],canonical["nodes"][j]],"status":status,"present":yes,"absent":no})
    body={"schema":"rara-structural-result-v1","challenge_digest":canonical["digest"],"base":base,"claims":claims,"historical_existence_established":False,"source_mutation_authorized":False}
    return {**body,"digest":hashlib.sha256(encode(body).encode()).hexdigest()}
