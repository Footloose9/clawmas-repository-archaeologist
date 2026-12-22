#!/usr/bin/env python3
"""Read-only evidence census of Git branch history. No merge, checkout, or deletion."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import threading
import winhide
from pathlib import Path
from report_output import write_report


def git_environment():
    # Do not inherit repository redirection or Git configuration injection.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def git_executable():
    """Resolve a Git binary this process can launch, preferring native Git.

    On Windows a PATH entry can be a store-aliased shim that CreateProcess
    refuses (WinError 5). Prefer the machine's native installation and fall
    back to PATH only when no native copy is found.
    """
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA")):
            if not base:
                continue
            for suffix in (("Git", "cmd", "git.exe"), ("Programs", "Git", "cmd", "git.exe")):
                candidate = os.path.join(base, *suffix)
                if os.path.isfile(candidate):
                    return candidate
    return shutil.which("git") or "git"


def git_command(repo, *args):
    # Trust exactly the repository being inspected. On Windows a checkout can be
    # owned by another local principal (for example a sandbox account), which
    # makes Git refuse to run unless that path is listed as safe. A relative or
    # symlinked path would not match, so pass the resolved absolute path.
    trusted = os.path.abspath(str(repo))
    return [git_executable(), "-c", "safe.directory=" + trusted,
            "-c", "core.autocrlf=false", "-C", str(repo), *args]


def git(repo, *args):
    result = winhide.run(git_command(repo, *args),
                            env=git_environment(), capture_output=True, check=True)
    return result.stdout


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_layout(repo):
    """Verify a standalone checkout or Git-linked worktree without mutating it."""
    root = Path(repo).resolve(strict=True)
    dot = root / ".git"
    if dot.is_symlink():
        raise ValueError("Symlinked .git control path is unsupported")
    if dot.is_dir():
        layout = "standalone"
    elif dot.is_file():
        layout = "linked_worktree"
    else:
        raise ValueError("Expected a Git checkout with .git directory or linked worktree file")
    actual_root = Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve(strict=True)
    if actual_root != root:
        raise ValueError("Git checkout root does not match requested repository")
    meta = Path(git(root, "rev-parse", "--absolute-git-dir").decode().strip()).resolve(strict=True)
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()).resolve(strict=True)
    if not meta.is_dir() or not common.is_dir():
        raise ValueError("Git metadata directory unavailable")
    if layout == "standalone":
        if meta != dot.resolve(strict=True) or common != meta:
            raise ValueError("Unexpected standalone Git metadata")
    else:
        raw = dot.read_text(encoding="utf-8").strip()
        if not raw.startswith("gitdir: "):
            raise ValueError("Malformed linked worktree control file")
        declared = Path(raw[len("gitdir: "):])
        if not declared.is_absolute():
            declared = dot.parent / declared
        if declared.resolve(strict=True) != meta:
            raise ValueError("Linked worktree .git target mismatch")
        if not (meta / "commondir").is_file() or meta.parent != (common / "worktrees").resolve(strict=True):
            raise ValueError("Linked worktree not associated with expected common repository")
        backlink = (meta / "gitdir").read_text(encoding="utf-8").strip()
        link = Path(backlink)
        if not link.is_absolute():
            link = meta / link
        if link.resolve(strict=True) != dot.resolve(strict=True):
            raise ValueError("Linked worktree backlink mismatch")
        declared_common = Path((meta / "commondir").read_text(encoding="utf-8").strip())
        if not declared_common.is_absolute():
            declared_common = meta / declared_common
        if declared_common.resolve(strict=True) != common:
            raise ValueError("Linked worktree shared metadata mismatch")
    if git(root, "rev-parse", "--is-bare-repository").strip() != b"false":
        raise ValueError("Bare Git repositories not supported")
    return {"kind": layout, "git_metadata": str(meta), "git_common_dir": str(common),
            "git_control_file_sha256": sha256(dot.read_bytes()) if layout == "linked_worktree" else None}


def tree(repo, ref):
    output = git(repo, "ls-tree", "-rz", "--full-tree", ref)
    objects = {}
    for record in filter(None, output.split(b"\x00")):
        meta, path = record.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        objects[path.decode("utf-8", "surrogateescape")] = {"oid": oid, "kind": kind, "mode": mode}
    return objects


# Each analysis opens its own cat-file process. Keep the active process
# thread-local so concurrent analyses in one interpreter cannot share or close
# another thread's pipe.
_CURRENT_CAT = threading.local()


def digest_blob(repo, oid):
    cat = getattr(_CURRENT_CAT, "cat", None)
    if cat is not None and cat.repo == str(Path(repo).resolve()):
        return cat.blob_sha256(oid)
    return sha256(git(repo, "cat-file", "blob", oid))


class _CatFile:
    """Per-analysis batched blob reader; identical bytes to digest_blob, one process."""

    def __init__(self, repo):
        self.repo = str(repo)
        self.proc = winhide.Popen(
            git_command(self.repo, "cat-file", "--batch"),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=git_environment())

    def blob_sha256(self, oid):
        try:
            self.proc.stdin.write(oid.encode("ascii") + b"\n")
            self.proc.stdin.flush()
            header = self.proc.stdout.readline()
            if not header:
                raise subprocess.CalledProcessError(128, ["git", "-C", self.repo, "cat-file", "blob", oid])
            parts = header.rstrip(b"\n").split(b" ")
            if len(parts) < 2 or parts[1] != b"blob":
                raise subprocess.CalledProcessError(128, ["git", "-C", self.repo, "cat-file", "blob", oid])
            size = int(parts[2])
            data = self.proc.stdout.read(size)
            terminator = self.proc.stdout.read(1)
            if len(data) != size or terminator != b"\n":
                raise subprocess.CalledProcessError(128, ["git", "-C", self.repo, "cat-file", "blob", oid])
            return sha256(data)
        except (BrokenPipeError, ValueError, OSError):
            raise subprocess.CalledProcessError(128, ["git", "-C", self.repo, "cat-file", "blob", oid])

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        proc = self.proc
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
            proc.wait()
        for pipe in (proc.stdout, proc.stderr):
            try:
                if pipe:
                    pipe.close()
            except OSError:
                pass
        return False


def graph_boundary(repo, layout=None):
    # Reuse an already-validated layout inside one census instead of spawning
    # Git for the same four metadata queries on every boundary check.
    meta = Path((layout or git_layout(repo))["git_common_dir"])
    grafts = meta / "info" / "grafts"
    if grafts.exists():
        raise ValueError("Unsupported grafted Git history")
    shallow = meta / "shallow"
    return {
        "shallow_boundary_sha256": sha256(shallow.read_bytes()) if shallow.exists() else None,
        "replacement_refs_sha256": sha256(git(repo, "for-each-ref", "--format=%(objectname) %(refname)", "refs/replace")),
    }


def analyze(repo, baseline="main"):
    with _CatFile(Path(repo).resolve()) as cat:
        previous = getattr(_CURRENT_CAT, "cat", None)
        _CURRENT_CAT.cat = cat
        try:
            return _analyze_batched(repo, baseline, cat)
        finally:
            _CURRENT_CAT.cat = previous


def _analyze_batched(repo, baseline, cat):
    repo = Path(repo).resolve()
    layout = git_layout(repo)
    boundary = graph_boundary(repo, layout)
    shallow = git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true"
    def ref_snapshot():
        return git(repo, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads")
    initial_refs = ref_snapshot()
    heads = {name.removeprefix("refs/heads/"): oid for oid, name in
             (line.split(" ", 1) for line in initial_refs.decode("utf-8", "surrogateescape").splitlines())}
    branches = sorted(heads)
    digests = {}
    def cached_digest(oid):
        if oid not in digests:
            digests[oid] = digest_blob(repo, oid)
        return digests[oid]
    if baseline not in branches:
        raise ValueError("Baseline branch does not exist")
    base_head = heads[baseline]
    base_tree = tree(repo, base_head)
    base_hashes = {}
    for path, obj in base_tree.items():
        if obj["kind"] == "blob":
            base_hashes.setdefault(cached_digest(obj["oid"]), []).append(path)
    snapshots = {}
    def record_snapshot(name, head, objects):
        for path, obj in sorted(objects.items()):
            if obj["kind"] == "blob":
                snapshots.setdefault(cached_digest(obj["oid"]), []).append({
                    "branch": name, "head": head, "path": path,
                    "mode": obj["mode"], "oid": obj["oid"]})
    record_snapshot(baseline, base_head, base_tree)
    entries = []
    for branch in branches:
        if branch == baseline:
            continue
        tip = heads[branch]
        ancestry = winhide.run(
            git_command(repo, "merge-base", "--all", base_head, tip),
            env=git_environment(), capture_output=True, check=False)
        if ancestry.returncode not in (0, 1):
            ancestry.check_returncode()
        bases = sorted(ancestry.stdout.decode().splitlines())
        fork = bases[0] if len(bases) == 1 else None
        commits = git(repo, "rev-list", "--reverse", tip, "--not", base_head).decode().splitlines()
        current = tree(repo, tip)
        record_snapshot(branch, tip, current)
        files = []
        for path, obj in sorted(current.items()):
            original = base_tree.get(path)
            if original == obj:
                continue
            digest = cached_digest(obj["oid"]) if obj["kind"] == "blob" else None
            if original is not None:
                status = "modified_same_path"
            elif obj["kind"] != "blob":
                status = "new_object_reference"
            elif digest in base_hashes:
                status = "content_already_in_baseline"
            else:
                status = "new_content"
            files.append({
                "path": path,
                "status": status,
                "sha256": digest,
                "git_blob": obj["oid"] if obj["kind"] == "blob" else None,
                "git_object": obj,
                "baseline_object": original,
                "baseline_same_content_paths": base_hashes.get(digest, []),
            })
        removed = sorted(path for path in base_tree if path not in current)
        entries.append({
            "branch": branch, "head": tip, "merge_base": fork,
            "merge_bases": bases,
            "branch_unique_commit_ids": list(commits),
            "observed_file_changes": files,
            "missing_from_branch_tree": removed,
            "classification": "distinct_from_baseline" if files or removed else "same_tree_as_baseline",
        })
    if ref_snapshot() != initial_refs:
        raise ValueError("Branch references changed during census")
    if (git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true") != shallow:
        raise ValueError("Shallow history state changed during census")
    if graph_boundary(repo, layout) != boundary:
        raise ValueError("Git graph boundary changed during census")
    return {
        "schema": "clawmas.archaeologist.census.v1",
        "graph_boundary": boundary,
        "repository_layout": layout,
        "working_tree_content_censused": False,
        "repository": str(repo),
        "baseline_branch": baseline,
        "baseline_head": base_head,
        "ancestry_complete": not shallow,
        "ancestry_scope": "locally_available_history" if shallow else "non_shallow_local_history",
        "branch_count_excluding_baseline": len(entries),
        "branches": entries,
        "snapshot_content_equivalence": [
            {"sha256": digest, "occurrences": occurrences,
             "historical_equivalence_proven": False}
            for digest, occurrences in sorted(snapshots.items())
            if len({item["branch"] for item in occurrences}) > 1
        ],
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
        write_report(arguments.repo, arguments.out, output)
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
