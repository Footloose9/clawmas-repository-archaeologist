#!/usr/bin/env python3
"""Read-only evidence census of Git branch history. No merge, checkout, or deletion."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    return result.stdout


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def tree(repo, ref):
    output = git(repo, "ls-tree", "-rz", "--full-tree", ref)
    objects = {}
    for record in filter(None, output.split(b"\x00")):
        meta, path = record.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        objects[path.decode("utf-8", "surrogateescape")] = {"oid": oid, "kind": kind, "mode": mode}
    return objects


def digest_blob(repo, oid):
    return sha256(git(repo, "cat-file", "blob", oid))


def analyze(repo, baseline="main"):
    repo = Path(repo).resolve()
    if not (repo / ".git").exists():
        raise ValueError("Expected a standalone non-bare Git repository with a .git directory")
    branches = sorted(filter(None, git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").decode().splitlines()))
    if baseline not in branches:
        raise ValueError("Baseline branch does not exist")
    base_head = git(repo, "rev-parse", "--verify", f"refs/heads/{baseline}").decode().strip()
    base_tree = tree(repo, base_head)
    base_hashes = {}
    for path, obj in base_tree.items():
        if obj["kind"] == "blob":
            base_hashes.setdefault(digest_blob(repo, obj["oid"]), []).append(path)
    entries = []
    for branch in branches:
        if branch == baseline:
            continue
        tip = git(repo, "rev-parse", "--verify", f"refs/heads/{branch}").decode().strip()
        fork = git(repo, "merge-base", base_head, tip).decode().strip()
        commits = filter(None, git(repo, "rev-list", "--reverse", f"{fork}..{tip}").decode().splitlines())
        current = tree(repo, tip)
        files = []
        for path, obj in sorted(current.items()):
            if obj["kind"] != "blob":
                continue
            digest = digest_blob(repo, obj["oid"])
            original = base_tree.get(path)
            if original and original["oid"] == obj["oid"]:
                continue
            if original is not None:
                status = "modified_same_path"
            elif digest in base_hashes:
                status = "content_already_in_baseline"
            else:
                status = "new_content"
            files.append({
                "path": path,
                "status": status,
                "sha256": digest,
                "git_blob": obj["oid"],
                "baseline_same_content_paths": base_hashes.get(digest, []),
            })
        removed = sorted(path for path in base_tree if path not in current)
        entries.append({
            "branch": branch, "head": tip, "merge_base": fork,
            "branch_unique_commit_ids": list(commits),
            "observed_file_changes": files,
            "missing_from_branch_tree": removed,
            "classification": "distinct_from_baseline" if files or removed else "same_tree_as_baseline",
        })
    return {
        "schema": "clawmas.archaeologist.census.v1",
        "repository": str(repo),
        "baseline_branch": baseline,
        "baseline_head": base_head,
        "branch_count_excluding_baseline": len(entries),
        "branches": entries,
        "constraints": {"mutates_repository": False, "deletes_files": False, "merges_branches": False},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--baseline", default="main")
    parser.add_argument("--out")
    arguments = parser.parse_args()
    report = analyze(arguments.repo, arguments.baseline)
    output = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if arguments.out:
        Path(arguments.out).write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
