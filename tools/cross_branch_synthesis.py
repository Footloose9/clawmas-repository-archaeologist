"""Synthesise a v2 archaeology census into cross-branch recovery groups.

The census already records per-branch facts: changed paths, content digests,
ancestry gates and cross-branch content equivalence.  This module reads that
report and answers the next question a human reviewer faces with several
unrecovered branches: which branches are independent, which change the same
paths, and which merely duplicate each other's content.

The synthesis is a pure, deterministic function of the report.  It reads no
repository, launches no Git process, performs no network access, and grants no
authority: every cluster that touches more than one branch is marked as a
human decision, and automatic merge/delete flags stay false.
"""
import argparse
import json
import sys
from pathlib import Path

SCHEMA = "clawmas.archaeologist.branch-synthesis.v1"
CENSUS_SCHEMA = "clawmas.archaeologist.census.v2"
ARCHIVE_GATES = ("NO_RECOVERY_REQUIRED_BY_ANCESTRY", "REVIEW_HISTORY_ONLY")


class SynthesisError(Exception):
    """The supplied census report cannot be synthesised."""


def _sorted(values):
    return sorted(v for v in values if v is not None)


def _branch_record(branch):
    changes = branch.get("observed_file_changes") or []
    present = {}
    deleted = set(branch.get("missing_from_branch_tree") or [])
    for change in changes:
        path = change.get("path")
        if not path:
            continue
        status = change.get("status")
        if status == "deleted_from_branch" or change.get("git_object") is None:
            deleted.add(path)
            present.pop(path, None)
        elif path not in deleted:
            present[path] = change.get("sha256")
    return {
        "branch": branch.get("branch"),
        "head": branch.get("head"),
        "classification": branch.get("classification"),
        "recovery_review_gate": branch.get("recovery_review_gate"),
        "unique_commit_count": len(branch.get("branch_unique_commit_ids") or []),
        "changed_paths": _sorted(set(present) | deleted),
        "present_paths": _sorted(present),
        "deleted_paths": _sorted(deleted),
        "paths_signed": present,
        "_changes": changes,
        "_gate": branch.get("recovery_review_gate"),
        "_classification": branch.get("classification"),
        "_unique": branch.get("branch_unique_commit_ids") or [],
        "_relocations": branch.get("exact_content_relocation_candidates") or [],
    }


def _disposition(record, alternative_groups):
    """Mirror the restoration architect's branch disposition from report fields."""
    gate = record["_gate"]
    classification = record["_classification"]
    changes = record["_changes"]
    statuses = [c.get("status") for c in changes]
    if gate in ARCHIVE_GATES or classification == "same_tree_as_baseline":
        if gate == "NO_RECOVERY_REQUIRED_BY_ANCESTRY":
            return "archive_no_restoration", "ancestry_requires_no_recovery"
        if gate == "REVIEW_HISTORY_ONLY":
            return "archive_no_restoration", "history_already_reverted_in_baseline"
        return "archive_no_restoration", "tree_matches_baseline"
    if gate == "MANUAL_REVIEW_OF_UNRELATED_HISTORY":
        return "candidate_for_human_choice", "unrelated_history_requires_review"
    if changes and all(s == "content_already_in_baseline" for s in statuses):
        deleted = set(record.get("deleted_paths") or [])
        sources = {item.get("from_path") for item in record.get("_relocations") or []}
        relocations_ok = not deleted or (bool(sources) and deleted <= sources)
        if relocations_ok:
            if record["_relocations"]:
                return "archive_content_equivalent", "content_already_present_at_another_path"
            return "archive_content_equivalent", "duplicate_content_already_in_baseline"
    if gate == "MANUAL_REVIEW_INCOMPLETE_HISTORY":
        return "candidate_for_human_choice", "incomplete_history_requires_review"
    if not record["_unique"]:
        return "archive_no_restoration", "no_branch_unique_commits"
    if record["branch"] in alternative_groups:
        return "candidate_for_human_choice", "cross_branch_content_equivalence"
    if gate != "MANUAL_REVIEW_OF_UNMERGED_HISTORY":
        return "candidate_for_human_choice", "unrecognized_review_gate"
    return "restoration_candidate", "unique_commits_absent_from_baseline"


class _Groups:
    """Union-find over branch names."""

    def __init__(self):
        self.parent = {}

    def find(self, name):
        self.parent.setdefault(name, name)
        while self.parent[name] != name:
            self.parent[name] = self.parent[self.parent[name]]
            name = self.parent[name]
        return name

    def union(self, left, right):
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[b] = a

    def clusters(self):
        out = {}
        for name in self.parent:
            out.setdefault(self.find(name), set()).add(name)
        return [sorted(members) for members in out.values() if len(members) > 1]


def synthesize(report):
    """Return the deterministic synthesis object for a census report dict."""
    if not isinstance(report, dict):
        raise SynthesisError("report must be a JSON object")
    schema = report.get("schema")
    if schema != CENSUS_SCHEMA:
        raise SynthesisError("expected %s report, found %r" % (CENSUS_SCHEMA, schema))
    branches = report.get("branches")
    if not isinstance(branches, list):
        raise SynthesisError("census report has no branches list")
    baseline = report.get("baseline_branch")
    for branch in branches:
        if not isinstance(branch, dict):
            raise SynthesisError("census branch entry must be a JSON object")
        changes = branch.get("observed_file_changes")
        if changes is not None and (not isinstance(changes, list) or
                                    any(not isinstance(c, dict) for c in changes)):
            raise SynthesisError("census branch file changes must be JSON objects")
    records = [_branch_record(b) for b in branches if b.get("branch") and b.get("branch") != baseline]
    if len({r["branch"] for r in records}) != len(records):
        raise SynthesisError("census report has duplicate branch names")
    by_name = {r["branch"]: r for r in records}

    equivalence_groups = []
    alternative_groups = {}
    eligible = {name for name, record in by_name.items()
                if not _disposition(record, {})[0].startswith("archive_")}
    raw_groups = report.get("cross_branch_content_equivalence") or []
    if not isinstance(raw_groups, list):
        raise SynthesisError("census equivalence groups must be a list")
    for group in raw_groups:
        if not isinstance(group, dict):
            raise SynthesisError("census equivalence group must be a JSON object")
        raw_occurrences = group.get("occurrences") or []
        if not isinstance(raw_occurrences, list) or any(
                not isinstance(o, dict) for o in raw_occurrences):
            raise SynthesisError("census equivalence occurrences must be JSON objects")
        occurrences = [o for o in raw_occurrences
                       if o.get("branch") in eligible]
        names = _sorted({o.get("branch") for o in occurrences})
        if len(names) < 2:
            continue
        equivalence_groups.append({
            "sha256": group.get("sha256"),
            "branches": names,
            "paths": sorted({"%s:%s" % (o.get("branch"), o.get("path")) for o in occurrences}),
            "interchangeability_proven": bool(group.get("interchangeability_proven")),
        })
        for name in names:
            alternative_groups.setdefault(name, []).append(group.get("sha256"))

    path_groups = _Groups()
    owners = {}
    for record in records:
        if record["branch"] not in eligible:
            continue
        for path in record["changed_paths"]:
            owners.setdefault(path, []).append(record["branch"])
    for names in owners.values():
        if len(names) > 1:
            path_groups.find(names[0])
            for other in names[1:]:
                path_groups.union(names[0], other)

    combined = _Groups()
    for members in path_groups.clusters():
        combined.find(members[0])
        for other in members[1:]:
            combined.union(members[0], other)
    for group in equivalence_groups:
        members = group["branches"]
        combined.find(members[0])
        for other in members[1:]:
            combined.union(members[0], other)

    for record in records:
        disposition, reason = _disposition(record, alternative_groups)
        record["disposition"] = disposition
        record["reason"] = reason

    clusters = []
    for members in sorted(combined.clusters()):
        shared_paths = []
        for path in sorted({p for name in members for p in by_name[name]["changed_paths"]}):
            touching = [n for n in members if path in by_name[n]["changed_paths"]]
            if len(touching) < 2:
                continue
            variants = []
            for name in touching:
                rec = by_name[name]
                variants.append({
                    "branch": name,
                    "state": "deleted" if path in rec["deleted_paths"] else "present",
                    "sha256": rec["paths_signed"].get(path),
                })
            digests = {v["sha256"] for v in variants if v["state"] == "present"}
            same_content = (all(v["state"] == "present" for v in variants)
                            and None not in digests and len(digests) == 1)
            shared_paths.append({"path": path, "branches": touching,
                                 "variants": variants, "same_content": bool(same_content)})
        digests = sorted({group["sha256"] for group in equivalence_groups
                          if set(group["branches"]) <= set(members)})
        relations = []
        if shared_paths:
            relations.append("shared_path")
        if digests:
            relations.append("equivalent_content")
        clustered = [by_name[n] for n in members]
        active = [r for r in clustered if r["disposition"] in
                  ("restoration_candidate", "candidate_for_human_choice")]
        if not active:
            action = "no_recovery_candidates_in_cluster"
        elif any(group.get("same_content") is False for group in shared_paths):
            action = "resolve_conflicting_shared_paths_then_choose"
        elif shared_paths:
            action = "choose_one_branch_for_shared_paths"
        else:
            action = "choose_one_equivalent_alternative"
        clusters.append({
            "id": "cluster-%02d" % (len(clusters) + 1),
            "branches": members,
            "relations": relations,
            "shared_paths": shared_paths,
            "equivalent_content_sha256": digests,
            "active_branches": sorted(r["branch"] for r in active),
            "disposition": "requires_human_choice",
            "recommended_action": action,
            "auto_merge_authorized": False,
            "auto_delete_authorized": False,
        })

    membership = {}
    for cluster in clusters:
        for name in cluster["branches"]:
            membership[name] = cluster["id"]

    branch_rows = []
    for record in records:
        branch_rows.append({
            "branch": record["branch"],
            "head": record["head"],
            "classification": record["classification"],
            "recovery_review_gate": record["recovery_review_gate"],
            "unique_commit_count": record["unique_commit_count"],
            "changed_paths": record["changed_paths"],
            "deleted_paths": record["deleted_paths"],
            "disposition": record["disposition"],
            "reason": record["reason"],
            "cluster": membership.get(record["branch"]),
            "includes_equivalent_content_of": sorted(
                {b for group in equivalence_groups if record["branch"] in group["branches"]
                 for b in group["branches"] if b != record["branch"]}),
            "auto_merge_authorized": False,
            "auto_delete_authorized": False,
        })

    recovery_order = []
    independent = sorted(
        (r for r in records
         if r["branch"] not in membership and r["disposition"] == "restoration_candidate"),
        key=lambda r: (len(r["changed_paths"]), r["branch"]))
    for record in independent:
        recovery_order.append({
            "order": len(recovery_order) + 1,
            "kind": "independent_branch",
            "branches": [record["branch"]],
            "action": "recover_independently",
            "requires_human_decision": False,
            "reason": "no shared changed path or equivalent content with another branch",
        })
    for cluster in sorted(clusters, key=lambda c: c["branches"]):
        active = [n for n in cluster["branches"] if by_name[n]["disposition"] in
                  ("restoration_candidate", "candidate_for_human_choice")]
        if not active:
            continue
        recovery_order.append({
            "order": len(recovery_order) + 1,
            "kind": "choice_cluster",
            "branches": active,
            "cluster": cluster["id"],
            "action": cluster["recommended_action"],
            "requires_human_decision": True,
            "reason": "branches share changed paths or equivalent content",
        })

    review_required = sorted(r["branch"] for r in records
                             if r["disposition"] == "candidate_for_human_choice")
    archived = sorted(r["branch"] for r in records
                      if r["disposition"].startswith("archive_"))
    return {
        "schema": SCHEMA,
        "source_schema": schema,
        "repository": report.get("repository"),
        "baseline_branch": baseline,
        "baseline_head": report.get("baseline_head"),
        "summary": {
            "branch_count": len(records),
            "cluster_count": len(clusters),
            "independent_branch_count": sum(1 for r in records if r["branch"] not in membership),
            "shared_path_groups": sum(1 for c in clusters if "shared_path" in c["relations"]),
            "equivalent_content_groups": sum(
                1 for c in clusters if "equivalent_content" in c["relations"]),
            "restoration_candidates": sum(
                1 for r in records if r["disposition"] == "restoration_candidate"),
            "requires_human_choice": len(review_required),
            "archived": len(archived),
            "auto_merge_authorized": False,
            "auto_delete_authorized": False,
        },
        "clusters": clusters,
        "equivalence_groups": equivalence_groups,
        "branches": branch_rows,
        "recovery_order": recovery_order,
        "constraints": {
            "mutates_repository": False,
            "merges_branches": False,
            "deletes_files": False,
            "network_access": False,
        },
        "interpretation_rules": {
            "equivalent_content_is_not_interchangeable": True,
            "shared_path_does_not_prove_conflict": True,
            "synthesis_grants_no_recovery_authority": True,
        },
    }


def load_report(path):
    path = Path(path)
    if path.is_dir():
        candidates = sorted(path.rglob("report.json"))
        if len(candidates) != 1:
            raise SynthesisError("expected exactly one report.json under %s, found %d" % (
                path, len(candidates)))
        path = candidates[0]
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SynthesisError("cannot read report: %s" % exc) from exc
    except ValueError as exc:
        raise SynthesisError("report is not valid JSON: %s" % exc) from exc


def write_synthesis(report, out_path):
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    out_path = Path(out_path)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except OSError as exc:
        raise SynthesisError("cannot write synthesis: %s" % exc) from exc
    return out_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Synthesise cross-branch recovery groups from a census report.")
    parser.add_argument("--report", required=True, help="census report.json or directory containing one")
    parser.add_argument("--out", help="write synthesis JSON here instead of stdout")
    args = parser.parse_args(argv)
    try:
        result = synthesize(load_report(args.report))
    except SynthesisError as exc:
        print("cross_branch_synthesis: %s" % exc, file=sys.stderr)
        return 2
    if args.out:
        try:
            write_synthesis(result, args.out)
        except SynthesisError as exc:
            print("cross_branch_synthesis: %s" % exc, file=sys.stderr)
            return 2
    else:
        sys.stdout.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
