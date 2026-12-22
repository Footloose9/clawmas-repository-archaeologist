#!/usr/bin/env python3
"""Run the official workflow over a corpus of local Git repositories.

Host-agnostic: repositories are discovered on disk and inspected from their own
local refs only. No GitHub account, remote API or network access is used, and
source repositories are opened read-only (fingerprinted before and after each
run to prove nothing was mutated).

Examples
--------
    python tools/run_local_corpus.py --scan C:/Users/me --work-dir C:/scratch/corpus --list-only
    python tools/run_local_corpus.py --scan C:/Users/me --work-dir C:/scratch/corpus --workers 3
    python tools/run_local_corpus.py --repos-from repos.json --work-dir C:/scratch/corpus
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import winhide
import sys
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
MAX_WORKERS = 8          # hard cap: protects the host from accidental worker floods
DEFAULT_WORKERS = 2
DEFAULT_SCAN_WORKERS = 4


def worker_count(value):
    """argparse type: positive worker count, capped to protect the host."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("worker count must be an integer")
    if n < 1 or n > MAX_WORKERS:
        raise argparse.ArgumentTypeError(
            "worker count must be between 1 and %d (host protection cap)" % MAX_WORKERS)
    return n


PRUNE = {
    "AppData", "node_modules", ".venv", "venv", "site-packages", "target",
    "$Recycle.Bin", "Windows", "Program Files", "Program Files (x86)", "ProgramData",
    ".cache", ".npm", ".rustup", ".cargo", ".gradle", ".m2", ".nuget", ".bun", ".deno",
    ".next", ".tox", "__pycache__",
}
_BAD_SEGMENTS = frozenset((".codex", "node_modules", "appdata"))
BAD_PARTS = tuple(os.sep + name + os.sep for name in sorted(_BAD_SEGMENTS))


def excluded_path(path):
    """True when any path segment is a directory that must not be audited.

    Both separators are honoured so exclusion does not silently widen when a
    path is inspected on a platform other than the one that produced it.
    """
    parts = [part for part in path.replace("\\", "/").lower().split("/") if part]
    return any(part in _BAD_SEGMENTS for part in parts)


def tool_env():
    """Environment for official tools: unbuffered output and ownership-safe git."""
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = "safe.directory"
    env["GIT_CONFIG_VALUE_0"] = "*"
    return env


def git_binary():
    """Prefer a native Git installation over store-aliased shims."""
    for candidate in (r"C:\Program Files\Git\cmd\git.exe",
                      r"C:\Program Files\Git\bin\git.exe",
                      "/usr/bin/git", "/usr/local/bin/git"):
        if os.path.isfile(candidate):
            return candidate
    return shutil.which("git") or "git"


GIT = git_binary()


def git(args, cwd=None, timeout=60):
    cmd = [GIT, "-c", "safe.directory=*", "-c", "core.longpaths=true"]
    if cwd:
        cmd += ["-C", str(cwd)]
    cmd += args
    return winhide.run(cmd, capture_output=True, text=True, timeout=timeout)


def discover(roots, max_depth=8):
    found = set()
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        for cur, dirs, files in os.walk(root):
            depth = cur[len(root):].count(os.sep)
            if depth > max_depth:
                dirs[:] = []
                continue
            if ".git" in dirs:
                found.add(cur)
                dirs.remove(".git")
            if ".git" in files:
                found.add(cur)
            dirs[:] = [d for d in dirs
                       if d not in PRUNE and not d.startswith("$")
                       and not os.path.islink(os.path.join(cur, d))]
    return sorted(found)


def probe(repo):
    """Return local-ref facts for one repository, or an error record."""
    try:
        head_probe = git(["symbolic-ref", "--short", "-q", "HEAD"], repo, 15)
        head = head_probe.stdout.strip() if head_probe.returncode == 0 else ""
        refs = git(["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
                   repo, 30)
        if refs.returncode != 0:
            return {"valid": False, "err": (refs.stderr or "").strip()[:200]}
        rows = [line for line in refs.stdout.splitlines() if line.strip()]
        names = [line.split(" ", 1)[1] for line in rows]
        names.sort()
        bare = git(["rev-parse", "--is-bare-repository"], repo, 15)
        return {
            "valid": True,
            "branches": len(names),
            "names": names,
            "head": head,
            "bare": bare.returncode == 0 and bare.stdout.strip() == "true",
            "sig": hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest()[:16],
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"valid": False, "err": type(exc).__name__}


def baseline_for(info):
    names = sorted(info["names"])
    if not names:
        return None
    for wanted in ("main", "master", info.get("head") or ""):
        if wanted and wanted in names:
            return wanted
    return names[0]


def select(repos, min_branches, max_branches, probes=None, allow_bad=False, workers=DEFAULT_SCAN_WORKERS):
    """Collapse duplicate copies and return one working-tree representative each."""
    workers = max(1, min(int(workers), MAX_WORKERS))
    probes = {} if probes is None else probes
    groups = defaultdict(list)
    pending = []
    for p in repos:
        if not allow_bad and excluded_path(p):
            continue
        info = probes.get(p)
        if info is None or "valid" not in info:
            pending.append(p)
        else:
            probes[p] = info
    if pending:
        print("probing %d repositories with %d workers..." % (len(pending), workers), flush=True)
        t0 = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for n, (p, info) in enumerate(zip(pending, pool.map(probe, pending)), 1):
                probes[p] = info
                if n % 100 == 0 or n == len(pending):
                    print("  probed %d/%d (%.0fs)" % (n, len(pending), time.time() - t0), flush=True)
    for p in repos:
        if not allow_bad and excluded_path(p):
            continue
        info = probes.get(p)
        if not info or not info.get("valid") or info.get("bare"):
            continue
        groups[info["sig"] if info["branches"] else "EMPTY:" + str(uuid.uuid4())].append(p)

    def rank(p):
        info = probes[p]
        return (1 if ".codex" in p.lower() else 0,
                0 if info.get("head") else 1,
                len(p), p)

    chosen = []
    for sig, paths in groups.items():
        p = sorted(paths, key=rank)[0]
        info = probes[p]
        b = info["branches"]
        if b < min_branches or (max_branches is not None and b > max_branches):
            continue
        chosen.append({"path": p, "baseline": baseline_for(info), "branches": b,
                       "head": info.get("head", ""), "sig": sig, "copies": len(paths)})
    chosen.sort(key=lambda r: (r["branches"], r["path"].lower()))
    return chosen, probes


def fingerprint(repo):
    """Read-only identity of a repository: HEAD, symbolic HEAD and every ref.

    A part that times out is recorded as None and ignored when comparing, so a
    slow filesystem can never be mistaken for a mutated repository.
    """
    parts = {}
    for key, args in (("head", ["rev-parse", "--verify", "HEAD"]),
                      ("sym", ["symbolic-ref", "-q", "HEAD"]),
                      ("refs", ["show-ref"])):
        try:
            r = git(args, repo, 90)
            parts[key] = hashlib.sha256(("%s\n%s" % (r.returncode, r.stdout)).encode()).hexdigest()[:16]
        except (OSError, subprocess.TimeoutExpired):
            parts[key] = None
    digest = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    return digest, parts

def _load_bundle(out):
    marker = out / "evidence.commit"
    if not marker.is_file():
        return None
    meta = json.loads(marker.read_text(encoding="utf-8"))
    stage = out / meta["stage"]
    report = json.loads((stage / "report.json").read_text(encoding="utf-8"))
    receipt = json.loads((stage / "receipt.json").read_text(encoding="utf-8"))
    return report, receipt


def _restoration_manifest_stats(restore_dir):
    """Inspect a retained restoration manifest without trusting patch counts alone.

    Returns (manifest_present, patch_count, error, manifest).  A missing manifest
    is (False, None, None, None).  An unreadable/non-object manifest, or a patch
    list that does not match the retained .patch files, is (True, None, error,
    manifest) so the report classifies the outcome as unverified instead of
    "no patches required".
    """
    mf = Path(restore_dir) / "manifest.json"
    if not mf.is_file():
        return False, None, None, None
    try:
        manifest = json.loads(mf.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return True, None, "%s: %s" % (type(exc).__name__, exc), None
    if not isinstance(manifest, dict):
        return True, None, "restoration manifest is not a JSON object", None
    patches = _manifest_patch_refs(manifest)
    if patches is None:
        return True, None, "manifest patch list is not an array of strings", manifest
    pdir = Path(restore_dir) / "patches"
    on_disk = (len([n for n in os.listdir(pdir) if n.endswith(".patch")])
               if pdir.is_dir() else 0)
    if patches:
        if len(patches) != on_disk:
            return (True, None,
                    "manifest lists %d patches but %d patch files are retained "
                    "(manifest does not match retained patches)"
                    % (len(patches), on_disk), manifest)
        return True, len(patches), None, manifest
    if "patches" in manifest or "trial_patches" in manifest:
        return True, 0, None, manifest
    # Legacy manifests with no patch metadata: retain the old file-count fallback.
    return True, on_disk, None, manifest


def _manifest_patch_refs(manifest):
    """Return the manifest's patch refs, or None when the manifest is malformed.

    Prefers an explicit ``patches``/``trial_patches`` array.  When that key is
    absent or empty, derives the patch set from the per-entry and integration
    patch paths, which is how the restoration manifest is actually written.
    """
    patches = manifest.get("patches")
    if patches is None:
        patches = manifest.get("trial_patches")
    if patches is None:
        patches = []
    if not isinstance(patches, list) or not all(isinstance(p, str) for p in patches):
        return None
    if patches:
        return list(dict.fromkeys(patches))
    refs = []
    entries = manifest.get("entries")
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("patch"), str):
                refs.append(entry["patch"])
    integration = manifest.get("integration")
    if isinstance(integration, dict) and isinstance(integration.get("patch"), str):
        refs.append(integration["patch"])
    return list(dict.fromkeys(refs))


def run_one(item, workdir, timeout, restore_timeout, restore_min_branches=0):
    tail = re.sub(r"[^A-Za-z0-9._-]+", "_", item["path"])[-64:]
    slug = tail + "-" + item["sig"][:8] + "-" + hashlib.sha256(item["path"].encode()).hexdigest()[:8]
    run_dir = workdir / "runs" / slug
    out = run_dir / "out"
    restore = run_dir / "restore"
    if run_dir.exists():
        shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    before, before_parts = fingerprint(item["path"])
    rec = {"path": item["path"], "sig": item["sig"], "baseline": item["baseline"],
           "branches": item["branches"], "copies": item["copies"], "run_dir": str(run_dir),
           "restoration_manifest_present": False, "restoration_patch_count": None,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    t0 = time.time()
    try:
        wf = winhide.run(
            [sys.executable, str(TOOLS / "run_workflow.py"), "--repo", item["path"],
             "--output", str(out), "--baseline", item["baseline"], "--timeout", str(timeout)],
            cwd=str(TOOLS.parent), capture_output=True, text=True,
            timeout=timeout * 6 + 120, env=tool_env())
        rec["workflow_rc"] = wf.returncode
        rec["workflow_seconds"] = round(time.time() - t0, 1)
        (run_dir / "workflow.log").write_text(wf.stdout + "\n--- stderr ---\n" + wf.stderr,
                                              encoding="utf-8", errors="replace")
        bundle = _load_bundle(out) if wf.returncode == 0 else None
        rec["success"] = bool(wf.returncode == 0 and bundle)
        if bundle:
            report, receipt = bundle
            summary = report.get("summary")
            rec["report_summary"] = json.dumps(summary)[:900] if summary is not None else None
            rec["report_keys"] = sorted(report.keys())
            rec["receipt_schema"] = receipt.get("schema")
            rec["exhibit_bytes"] = (out / "exhibit.html").stat().st_size if (out / "exhibit.html").is_file() else 0
        else:
            tail = ((wf.stderr or wf.stdout) or "").strip()[-600:]
            rec["error"] = tail
        if rec["success"] and item["branches"] < restore_min_branches:
            rec["restore_skipped"] = True
        if rec["success"] and item["branches"] >= restore_min_branches:
            t1 = time.time()
            try:
                ra = winhide.run(
                    [sys.executable, str(TOOLS / "restoration_architect.py"), "--repo", item["path"],
                     "--bundle", str(out / "evidence"), "--output", str(restore),
                     "--timeout", str(restore_timeout)],
                    cwd=str(TOOLS.parent), capture_output=True, text=True,
                    timeout=restore_timeout * 4 + 120, env=tool_env())
                rec["restore_rc"] = ra.returncode
                rec["restore_ok"] = ra.returncode == 0
                if ra.returncode != 0:
                    rec["restore_error"] = ((ra.stderr or ra.stdout) or "").strip()[-400:]
            except subprocess.TimeoutExpired:
                rec["restore_ok"] = False
                rec["restore_error"] = "restoration timed out after %ss" % round(time.time() - t1, 1)
            except Exception as exc:  # noqa: BLE001
                rec["restore_ok"] = False
                rec["restore_error"] = "restoration could not launch: %s: %s" % (type(exc).__name__, exc)
            rec["restore_seconds"] = round(time.time() - t1, 1)
            present, patch_count, manifest_error, manifest = _restoration_manifest_stats(restore)
            rec["restoration_manifest_present"] = present
            rec["restoration_patch_count"] = patch_count
            if manifest_error:
                rec["restore_manifest_error"] = manifest_error
            if manifest_error:
                rec["restore_patches"] = None
            elif isinstance(manifest, dict):
                patches = manifest.get("patches")
                if patches is None:
                    patches = manifest.get("trial_patches")
                if patches is None:
                    patches = []
                rec["restore_patches"] = (len(patches)
                                         if isinstance(patches, list)
                                         and all(isinstance(p, str) for p in patches) else None)
    except subprocess.TimeoutExpired:
        rec["success"] = False
        rec["error"] = "timeout after %ss" % round(time.time() - t0, 1)
    except Exception as exc:  # noqa: BLE001
        rec["success"] = False
        rec["error"] = "%s: %s" % (type(exc).__name__, exc)
    rec["seconds"] = round(time.time() - t0, 1)
    after, after_parts = fingerprint(item["path"])
    rec["mutated"] = any(after_parts.get(k) != before_parts[k]
                         for k in before_parts if before_parts.get(k) is not None)
    rec["fingerprint"] = before[:16]
    rec["fingerprint_unverified"] = any(before_parts.get(k) is None or after_parts.get(k) is None
                                        for k in before_parts)
    rec["fingerprint_parts"] = {"before": before_parts, "after": after_parts}
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scan", action="append", default=[],
                   help="directory tree to scan for Git repositories (repeatable; default: home)")
    p.add_argument("--repos-from", type=Path,
                   help="JSON file holding an explicit list of repository paths")
    p.add_argument("--work-dir", required=True, type=Path,
                   help="scratch directory for run outputs and results.jsonl")
    p.add_argument("--list-only", action="store_true", help="print the deduplicated corpus and exit")
    p.add_argument("--min-branches", type=int, default=1)
    p.add_argument("--max-branches", type=int, default=None)
    p.add_argument("--limit", type=int, default=0, help="run at most N repositories (0 = all)")
    p.add_argument("--workers", type=worker_count, default=DEFAULT_WORKERS,
                   help="concurrent repositories (default %d, max %d)" % (DEFAULT_WORKERS, MAX_WORKERS))
    p.add_argument("--scan-workers", type=worker_count, default=DEFAULT_SCAN_WORKERS,
                   help="concurrent repository probes during discovery (default %d, max %d)"
                        % (DEFAULT_SCAN_WORKERS, MAX_WORKERS))
    p.add_argument("--timeout", type=float, default=600.0, help="per-step timeout passed to run_workflow")
    p.add_argument("--restore-timeout", type=float, default=300.0)
    p.add_argument("--restore-min-branches", type=int, default=0,
                   help="Only distill a restoration plan for repositories with at least N branches")
    p.add_argument("--include-repos", action="append", default=[],
                   help="explicit additional repository paths to run (e.g. GitHub clones)")
    a = p.parse_args()

    workdir = a.work_dir.expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    if a.repos_from:
        repos = [str(Path(x).expanduser()) for x in json.loads(a.repos_from.read_text(encoding="utf-8"))]
    else:
        roots = a.scan or [str(Path.home())]
        t0 = time.time()
        repos = discover(roots)
        print("discovered %d candidate work trees in %.1fs" % (len(repos), time.time() - t0), flush=True)
    repo_set = list(dict.fromkeys(repos + [os.path.abspath(os.path.expanduser(x)) for x in a.include_repos]))
    inventory_path = workdir / "inventory.json"
    probes = json.loads(inventory_path.read_text(encoding="utf-8")) if inventory_path.is_file() else {}
    seed = workdir / "inventory_seed.json"
    if seed.is_file():
        for k, v in json.loads(seed.read_text(encoding="utf-8")).items():
            probes.setdefault(k, v)
    t0 = time.time()
    kept = {}
    for k, v in probes.items():
        if k in repo_set and "valid" in v:
            kept[k] = v
    probes = kept
    chosen, probes = select(repo_set, a.min_branches, a.max_branches, probes,
                            allow_bad=bool(a.repos_from), workers=a.scan_workers)
    inventory_path.write_text(json.dumps(probes, indent=0), encoding="utf-8")
    if a.limit:
        chosen = chosen[:a.limit]
    dist = defaultdict(int)
    for c in chosen:
        dist[c["branches"]] += 1
    print("selected %d unique repositories (probe pass %.1fs); branch-count histogram: %s"
          % (len(chosen), time.time() - t0, dict(sorted(dist.items()))), flush=True)
    if a.list_only:
        for c in chosen:
            print("%4d branches | baseline %-20s | %s" % (c["branches"], c["baseline"], c["path"]))
        return

    results_path = workdir / "results.jsonl"
    done = set()
    if results_path.is_file():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if r.get("path"):
                    done.add(r["path"])
            except ValueError:
                continue
    todo = [c for c in chosen if c["path"] not in done]
    print("running %d repositories (%d already in results.jsonl), workers=%d"
          % (len(todo), len(done), a.workers), flush=True)
    lock = threading.Lock()
    ok = 0
    fail = 0
    idx = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
        futures = {pool.submit(run_one, item, workdir, a.timeout, a.restore_timeout,
                               a.restore_min_branches): item
                   for item in todo}
        for fut in concurrent.futures.as_completed(futures):
            idx += 1
            try:
                rec = fut.result()
            except Exception as exc:  # noqa: BLE001
                rec = {"path": futures[fut]["path"], "success": False, "error": repr(exc)}
            with lock:
                with results_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
                if rec.get("success"):
                    ok += 1
                else:
                    fail += 1
                print("[%d/%d] %s | %d branches | base=%s | %.0fs | restore=%s | mutated=%s | %s"
                      % (idx, len(todo), "OK " if rec.get("success") else "FAIL",
                         rec.get("branches", 0), rec.get("baseline"), rec.get("seconds", 0),
                         rec.get("restore_ok"), rec.get("mutated"), rec.get("path")), flush=True)
                if not rec.get("success"):
                    print("      error: %s" % (rec.get("error") or "")[:300].replace("\n", " "), flush=True)
    print("DONE ok=%d fail=%d" % (ok, fail), flush=True)


if __name__ == "__main__":
    main()
