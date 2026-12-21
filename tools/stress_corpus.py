#!/usr/bin/env python3
"""Build and run a hostile local Git repository corpus.

The corpus lives in a disposable work directory and exercises repository
shapes that ordinary laptop repositories present in practice: spaces and
Unicode in paths, detached HEADs, shallow object stores, broken linked
worktrees, bare and empty repositories, binary blobs, and a repository with
at least 800 branches.  Every fixture is generated locally with Git; nothing
is fetched over the network.

Analysis and restoration are run through the official local tools.  Source
repositories are fingerprinted before and after every attempt, so the report
can state plainly whether a case was analysed, failed closed, or skipped
without mutating the source.

Examples
--------
    python tools/stress_corpus.py build --work-dir C:/scratch/ra-stress
    python tools/stress_corpus.py run --work-dir C:/scratch/ra-stress --out C:/scratch/ra-stress/out
"""
import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import time
from pathlib import Path

import winhide
import run_local_corpus as rlc

SCHEMA = "repository-archaeologist.stress-report.v1"
DEFAULT_MANY_BRANCHES = 850


class StressError(Exception):
    """A controlled failure while building or running the stress corpus."""


def _git(path, *args, input_text=None, input_bytes=None, timeout=120, check=True):
    command = [rlc.GIT, "-c", "safe.directory=*", "-c", "core.longpaths=true",
               "-c", "user.name=Stress Test", "-c", "user.email=stress@example.invalid",
               "-c", "commit.gpgsign=false"]
    if path is not None:
        command += ["-C", str(path)]
    command += list(args)
    if input_bytes is not None:
        result = winhide.run(command, capture_output=True, input=input_bytes, timeout=timeout,
                             env=rlc.tool_env())
        result.stdout = (result.stdout or b"").decode("utf-8", "replace")
        result.stderr = (result.stderr or b"").decode("utf-8", "replace")
    else:
        result = winhide.run(command, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", input=input_text, timeout=timeout,
                             env=rlc.tool_env())
    if check and result.returncode != 0:
        raise StressError("git %s failed (exit %s): %s" % (
            " ".join(args[:2]), result.returncode, (result.stderr or result.stdout)[-300:]))
    return result


def _init(path):
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    _git(path, "checkout", "-q", "-b", "main")


def _commit(path, message):
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", message)


def _write(path, name, data):
    target = path / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass
    payload = data if isinstance(data, bytes) else data.encode("utf-8")
    if target.exists():
        with open(target, "r+b") as handle:
            handle.seek(0)
            handle.write(payload)
            handle.truncate()
    else:
        target.write_bytes(payload)


def _source_with_two_branches(root, name):
    path = root / name
    _init(path)
    _write(path, "README.md", "# stress fixture\n")
    _commit(path, "initial")
    _git(path, "checkout", "-q", "-b", "feature")
    _write(path, "feature.txt", "feature work\n")
    _commit(path, "feature change")
    _git(path, "checkout", "-q", "main")
    return path


def _build_spaces_unicode(root):
    path = root / "repo with spaces & naïve-東京"
    _init(path)
    _write(path, "README.md", "unicode path fixture\n")
    _commit(path, "initial")
    _git(path, "checkout", "-q", "-b", "feature")
    _write(path, "notes/naïve.txt", "café\n")
    _commit(path, "add unicode note")
    _git(path, "checkout", "-q", "main")
    return {"name": "spaces_unicode_path", "path": str(path), "expectation": "analyzed",
            "baseline": "main", "branches": 2, "restore": True, "detail": "spaces and Unicode in path and file names"}


def _build_detached(root):
    path = _source_with_two_branches(root, "detached-head")
    _git(path, "checkout", "-q", "--detach", "main")
    return {"name": "detached_head", "path": str(path), "expectation": "analyzed",
            "baseline": "main", "branches": 2, "restore": True, "detail": "HEAD detached at main tip"}


def _build_shallow(root):
    source = _source_with_two_branches(root, "shallow-source")
    _write(source, "history.txt", "second\n")
    _commit(source, "second")
    shallow = root / "shallow-store"
    _git(None, "clone", "-q", "--depth", "1", "--no-single-branch", "--no-local", str(source), str(shallow))
    return {"name": "shallow_object_store", "path": str(shallow), "expectation": "analyzed",
            "baseline": "main", "branches": 2, "restore": False,
            "detail": "depth-1 clone with truncated history"}


def _build_broken_worktree(root):
    source = _source_with_two_branches(root, "worktree-source")
    linked = root / "broken worktree"
    _git(source, "worktree", "add", "-q", "-b", "linked", str(linked), "main")
    _write(linked, ".git", "gitdir: C:/nonexistent/ra-stress-missing-worktree\n")
    return {"name": "broken_linked_worktree", "path": str(linked), "expectation": "failed_closed",
            "baseline": "main", "branches": 0, "restore": False,
            "detail": "linked worktree .git pointer points at a missing gitdir"}


def _build_bare(root):
    source = _source_with_two_branches(root, "bare-source")
    bare = root / "bare-repository.git"
    _git(None, "clone", "-q", "--bare", str(source), str(bare))
    return {"name": "bare_repository", "path": str(bare), "expectation": "skipped",
            "baseline": "main", "branches": 2, "restore": False,
            "detail": "bare repository is not a working tree and must be skipped"}


def _build_empty(root):
    path = root / "empty-repository"
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    return {"name": "empty_repository", "path": str(path), "expectation": "skipped",
            "baseline": None, "branches": 0, "restore": False,
            "detail": "repository with no commits or local branches"}


def _build_binary(root):
    path = root / "binary-blobs"
    _init(path)
    _write(path, "payload.bin", b"\x00\x01\x02binary\xff\x00")
    _commit(path, "add binary blob")
    _git(path, "checkout", "-q", "-b", "feature")
    _write(path, "payload.bin", b"\x00\x01\x03changed\xfe\x00\x00")
    _commit(path, "change binary blob")
    _git(path, "checkout", "-q", "main")
    return {"name": "binary_blob_restoration", "path": str(path), "expectation": "analyzed",
            "baseline": "main", "branches": 2, "restore": True,
            "allow_restore_failure": True,
            "detail": "binary blobs; restoration may fail closed but source must not mutate"}


def _build_many_branches(root, count):
    path = root / "many-branches"
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    stream = ["blob\nmark :1\ndata 17\nstress main line\n"]
    stream.append("commit refs/heads/main\nmark :2\n"
                  "committer Stress Test <stress@example.invalid> 1700000000 +0000\n"
                  "data 13\ninitial main\nM 100644 :1 README.md\n")
    for i in range(count):
        name = "branch-%04d" % i
        body = "work for %s\n" % name
        raw = body.encode("utf-8")
        stream.append("commit refs/heads/%s\nmark :%d\n"
                      "committer Stress Test <stress@example.invalid> %d +0000\n"
                      "data %d\nbranch %s\nfrom :2\n"
                      "M 100644 inline branches/%s.txt\ndata %d\n%s" % (
                          name, 1000 + i, 1700000000 + i, len(name) + 8, name,
                          name, len(raw), body))
    _git(path, "fast-import", "--quiet", input_bytes="".join(stream).encode("utf-8"), timeout=180)
    _git(path, "checkout", "-q", "main")
    refs = _git(path, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    actual = len([line for line in refs.stdout.splitlines() if line.strip()])
    if actual != count + 1:
        raise StressError("many-branches fixture created %d branches, expected %d" % (actual, count + 1))
    return {"name": "many_branches_%d" % (count + 1), "path": str(path), "expectation": "analyzed",
            "baseline": "main", "branches": actual, "restore": False, "timeout": 1800,
            "detail": "%d local branches over one small history" % actual}


def build(work_dir, many_branches=DEFAULT_MANY_BRANCHES):
    work_dir = Path(work_dir).resolve()
    if work_dir.exists() and any(work_dir.iterdir()):
        raise StressError("work directory is not empty: %s" % work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        _build_spaces_unicode(work_dir),
        _build_detached(work_dir),
        _build_shallow(work_dir),
        _build_broken_worktree(work_dir),
        _build_bare(work_dir),
        _build_empty(work_dir),
        _build_binary(work_dir),
        _build_many_branches(work_dir, many_branches),
    ]
    manifest = {"schema": "repository-archaeologist.stress-corpus.v1",
                "cases": cases}
    (work_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True),
                                            encoding="utf-8")
    return manifest


def _case_record(entry, work_dir, timeout=120, restore_timeout=90):
    path = entry["path"]
    name = entry["name"]
    info = rlc.probe(path)
    expected = entry["expectation"]
    base = {"name": name, "expectation": expected, "detail": entry.get("detail", "")}
    if expected == "skipped":
        chosen, _ = rlc.select([path], 1, None, probes={path: info}, allow_bad=True, workers=1)
        if chosen:
            raise AssertionError("expected %s to be skipped, selection kept it" % name)
        return dict(base, passed=True, outcome="skipped",
                    note="selection excludes this repository shape",
                    probe={"valid": bool(info.get("valid")), "bare": bool(info.get("bare")),
                           "branches": info.get("branches", 0)})
    if expected == "failed_closed":
        item = {"path": path, "sig": info.get("sig") or "invalid", "baseline": entry["baseline"],
                "branches": info.get("branches", 0), "copies": 1}
        rec = rlc.run_one(item, Path(work_dir) / "runs", 90, 60, restore_min_branches=10 ** 9)
        passed = (not rec["success"]) and (not rec["mutated"])
        if not passed:
            raise AssertionError("%s did not fail closed: success=%s mutated=%s" % (
                name, rec["success"], rec["mutated"]))
        return dict(base, passed=True, outcome="failed_closed",
                    note="workflow refused the broken repository and source is unchanged",
                    mutated=rec["mutated"], error=(rec.get("error") or "")[-240:])
    if not info.get("valid"):
        raise AssertionError("%s is not a valid Git repository: %s" % (name, info.get("err")))
    item = {"path": path, "sig": info["sig"], "baseline": entry["baseline"],
            "branches": info["branches"], "copies": 1}
    if entry["baseline"] not in info["names"]:
        raise AssertionError("%s baseline %s absent" % (name, entry["baseline"]))
    restore_min = 0 if entry.get("restore") else 10 ** 9
    rec = rlc.run_one(item, Path(work_dir) / "runs",
                      entry.get("timeout", timeout if timeout is not None else 120),
                      restore_timeout if restore_timeout is not None else entry.get("restore_timeout", 90),
                      restore_min_branches=restore_min)
    problems = []
    if not rec.get("success"):
        problems.append("analysis failed: %s" % (rec.get("error") or "")[-200:])
    if rec.get("mutated"):
        problems.append("source repository was mutated")
    if rec.get("fingerprint_unverified"):
        problems.append("source fingerprint could not be verified")
    if entry.get("restore"):
        if "restore_rc" not in rec:
            problems.append("restoration was not attempted")
        elif not rec.get("restore_ok") and not entry.get("allow_restore_failure"):
            problems.append("restoration failed: %s" % (rec.get("restore_error") or "")[-200:])
    if problems:
        raise AssertionError("; ".join(problems))
    outcome = "analyzed"
    if entry.get("restore"):
        outcome += "+restored" if rec.get("restore_ok") else "+restore_failed_closed"
    note = "source unmutated; %d branch(es)" % info["branches"]
    if rec.get("restore_error"):
        note += "; restoration error recorded: %s" % rec["restore_error"][-120:]
    return dict(base, passed=True, outcome=outcome, note=note,
                probe={"valid": True, "bare": False, "branches": info["branches"]},
                mutated=False, restore_ok=rec.get("restore_ok"),
                fingerprint=rec.get("fingerprint"))


def run(work_dir, out_dir, timeout=None, restore_timeout=None, only=None):
    work_dir = Path(work_dir).resolve()
    out_dir = Path(out_dir).resolve()
    manifest_path = work_dir / "manifest.json"
    if not manifest_path.is_file():
        raise StressError("corpus manifest not found; run build first: %s" % manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest["cases"]
    if only:
        wanted = set(only)
        cases = [entry for entry in cases if entry["name"] in wanted]
        missing = wanted - {entry["name"] for entry in cases}
        if missing:
            raise StressError("unknown stress case(s): %s" % ", ".join(sorted(missing)))
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    failures = 0
    with (out_dir / "stress_records.jsonl").open("w", encoding="utf-8") as fh:
        for entry in cases:
            started = time.time()
            try:
                record = _case_record(entry, work_dir, timeout, restore_timeout)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                record = {"name": entry["name"], "expectation": entry["expectation"],
                          "passed": False, "outcome": "failure",
                          "note": "%s: %s" % (type(exc).__name__, exc)}
            record["seconds"] = round(time.time() - started, 1)
            reports.append(record)
            fh.write(json.dumps(record, sort_keys=True) + "\n")
            fh.flush()
            print("[%s] %-28s %s (%.1fs)" % (
                "PASS" if record["passed"] else "FAIL", record["name"],
                record["outcome"], record["seconds"]), flush=True)
    stable = [{k: v for k, v in r.items() if k != "seconds"} for r in reports]
    summary = {
        "total": len(stable),
        "passed": sum(1 for r in stable if r.get("passed")),
        "failed": sum(1 for r in stable if not r.get("passed")),
        "outcomes": sorted({r.get("outcome") for r in stable}),
    }
    report = {"schema": SCHEMA, "summary": summary, "cases": stable}
    (out_dir / "stress_report.json").write_text(json.dumps(report, indent=2, sort_keys=True),
                                                encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="generate disposable fixture repositories")
    b.add_argument("--work-dir", required=True, type=Path)
    b.add_argument("--many-branches", type=int, default=DEFAULT_MANY_BRANCHES,
                   help="number of extra branches in the scale fixture (default 850)")
    r = sub.add_parser("run", help="run the workflow over an existing stress corpus")
    r.add_argument("--work-dir", required=True, type=Path)
    r.add_argument("--out", required=True, type=Path)
    r.add_argument("--timeout", type=int, default=None,
                   help="override per-case analysis ceiling (default: manifest value, else 120s)")
    r.add_argument("--restore-timeout", type=int, default=None,
                   help="override restoration ceiling (default: manifest value, else 90s)")
    r.add_argument("--only", nargs="+", default=None,
                   help="run only the named stress cases")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            if args.many_branches < 1:
                raise StressError("--many-branches must be positive")
            manifest = build(args.work_dir, args.many_branches)
            print("built %d stress cases in %s" % (len(manifest["cases"]), args.work_dir))
            return 0
        report = run(args.work_dir, args.out, args.timeout, args.restore_timeout, args.only)
        print("stress cases: %d passed, %d failed" % (
            report["summary"]["passed"], report["summary"]["failed"]))
        return 0 if report["summary"]["failed"] == 0 else 2
    except StressError as exc:
        print("stress corpus error: %s" % exc, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
