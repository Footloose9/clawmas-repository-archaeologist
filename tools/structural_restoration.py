"""Translate explicitly observed dependency relations into structural challenges.

Undirected projection is not a causal or historical reconstruction.
No inferred edge authorizes source mutation.
"""
import hashlib
import json
import re

def challenge(revision,nodes,observations,assumptions=()):
    if not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{40}",revision):
        raise ValueError("full source revision required")
    nodes=list(nodes)
    if any(not isinstance(node,str) or not node.strip() for node in nodes) or len(set(nodes))!=len(nodes):
        raise ValueError("distinct nonempty node identities required")
    nodes=sorted(nodes)
    index={node:i for i,node in enumerate(nodes)}
    required=set()
    forbidden=set()
    evidence=[]
    for observation in observations:
        a,b=observation["nodes"]
        if a not in index or b not in index:
            raise ValueError("observation outside declared universe")
        ref=observation["evidence"]
        state=observation["state"]
        if a==b or not isinstance(ref,str) or not ref.strip():
            raise ValueError("invalid observation")
        edge=tuple(sorted((index[a],index[b])))
        if state=="present":
            required.add(edge)
        elif state=="absent":
            forbidden.add(edge)
        else:
            raise ValueError("unknown is not an observation")
        evidence.append({"edge":list(edge),"state":state,"evidence":ref})
    active=sorted(set(assumptions))
    if not set(active)<={"connected","acyclic"}:
        raise ValueError("unsupported graph assumption")
    packet={"schema":"rara-structural-challenge-v1","revision":revision,"nodes":nodes,
            "query":{"n":len(nodes),"required":sorted(required),"forbidden":sorted(forbidden),"assumptions":active},
            "evidence":sorted(evidence,key=lambda e:json.dumps(e,sort_keys=True)),
            "projection":"undirected","evidence_authentication":"unverified","historical_existence_established":False,"authority":"advisory","source_mutation_authorized":False}
    packet["digest"]=hashlib.sha256(json.dumps(packet,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return packet
