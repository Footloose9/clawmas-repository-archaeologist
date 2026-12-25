"""Represent declared repository architecture without executing repository code."""
import argparse
import json
from temporal_reconciliation import oid


def normalize(graph):
    revision = oid(graph["revision"])
    nodes = {}
    for node in graph["nodes"]:
        key = node["id"]
        if not isinstance(key, str) or not key.strip() or key in nodes:
            raise ValueError("invalid or duplicate component identity")
        for field in ("kind", "evidence"):
            if not isinstance(node[field], str) or not node[field].strip():
                raise ValueError("missing component " + field)
        nodes[key] = {field: node[field] for field in ("id", "kind", "evidence")}
    edges = set()
    for edge in graph["edges"]:
        source, target, relation = (edge[k] for k in ("source", "target", "relation"))
        if source not in nodes or target not in nodes:
            raise ValueError("edge references unknown component")
        if not isinstance(relation, str) or not relation.strip():
            raise ValueError("missing relationship type")
        edges.add((source, target, relation))
    return revision, nodes, edges


def compare(observed, desired):
    old_rev, old, old_edges = normalize(observed)
    new_rev, new, new_edges = normalize(desired)
    def edge_rows(edges):
        return [dict(source=s, target=t, relation=r) for s,t,r in sorted(edges)]
    return {"schema": "repository-archaeologist.architecture-delta.v1",
            "observed_revision": old_rev, "desired_revision": new_rev,
            "added_components": [new[k] for k in sorted(new.keys()-old.keys())],
            "removed_components": [old[k] for k in sorted(old.keys()-new.keys())],
            "changed_components": [{"before": old[k], "after": new[k]}
                                   for k in sorted(old.keys() & new.keys())
                                   if old[k]["kind"] != new[k]["kind"]],
            "added_relationships": edge_rows(new_edges-old_edges),
            "removed_relationships": edge_rows(old_edges-new_edges),
            "recommendation_only": True, "evidence_authenticated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observed")
    parser.add_argument("desired")
    args = parser.parse_args()
    try:
        with open(args.observed, encoding="utf-8") as stream:
            observed = json.load(stream)
        with open(args.desired, encoding="utf-8") as stream:
            desired = json.load(stream)
        result = compare(observed, desired)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
