"""CI gate for a review dossier: verify integrity and re-derive evidence.

A dossier is a review artifact, not authority.  A CI job needs one question
answered before it trusts that artifact: does every recorded byte still match
the manifest, and does the evidence still re-derive from the live repository?
This module answers both.  Any mismatch, missing file, unexpected file, false
invariant or failed re-derivation makes the gate fail closed with exit code 2.

It reads the dossier and the repository only.  It never writes to either.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import winhide

SCHEMA = "clawmas.archaeologist.ci-gate.v1"
DOSSIER_SCHEMA = "repository-archaeologist.dossier.v1"
TOOLS = Path(__file__).resolve().parent


class GateError(Exception):
    pass


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError("cannot read dossier manifest: %s" % exc) from exc
    if not isinstance(data, dict):
        raise GateError("dossier manifest is not an object")
    return data


def _safe_member(dossier, rel):
    """Return the dossier path for a manifest key, or None if it could escape."""
    if not isinstance(rel, str) or not rel or "\\" in rel or "\x00" in rel or ":" in rel:
        return None
    candidate = Path(rel)
    if candidate.is_absolute() or candidate.drive:
        return None
    if any(part in ("", ".", "..") for part in candidate.parts):
        return None
    current = dossier
    for part in candidate.parts:
        current = current / part
        if current.is_symlink() or _is_reparse(current):
            return None
    try:
        if not Path(os.path.realpath(current)).is_relative_to(Path(os.path.realpath(dossier))):
            return None
    except (OSError, ValueError):
        return None
    return current


def _is_reparse(path):
    """True for a Windows junction or other reparse point (not a plain symlink)."""
    checker = getattr(path, "is_junction", None)
    try:
        return bool(checker()) if checker is not None else False
    except OSError:
        return True


def _inventory(dossier):
    """Return (files, links): every regular file and every link found under dossier."""
    files, links, stack = set(), [], [dossier]
    while stack:
        folder = stack.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                path = Path(entry.path)
                rel = path.relative_to(dossier).as_posix()
                if path.is_symlink() or _is_reparse(path):
                    links.append(rel)
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append(path)
                else:
                    files.add(rel)
    return files, links


def check_manifest(dossier, manifest):
    """Every file listed in the manifest must match; nothing extra or missing."""
    problems = []
    recorded = manifest.get("files")
    if not isinstance(recorded, dict) or not recorded:
        return ["manifest has no files inventory"]
    for rel, meta in sorted(recorded.items()):
        path = _safe_member(dossier, rel)
        if path is None:
            problems.append("unsafe manifest path: %s" % (rel,))
            continue
        if (not isinstance(meta, dict) or not isinstance(meta.get("sha256"), str) or
                not isinstance(meta.get("bytes"), int) or isinstance(meta.get("bytes"), bool)):
            problems.append("malformed manifest entry: %s" % rel)
            continue
        if not path.is_file() or path.is_symlink() or _is_reparse(path):
            problems.append("missing or non-regular file: %s" % rel)
            continue
        try:
            if _sha256(path) != meta["sha256"]:
                problems.append("sha256 mismatch: %s" % rel)
            elif path.stat().st_size != meta["bytes"]:
                problems.append("size mismatch: %s" % rel)
        except OSError as exc:
            problems.append("unreadable file: %s (%s)" % (rel, exc))
    try:
        actual, links = _inventory(dossier)
    except OSError as exc:
        return problems + ["cannot inventory dossier: %s" % exc]
    for rel in sorted(actual - set(recorded) - {"manifest.json"}):
        problems.append("unexpected file not in manifest: %s" % rel)
    for rel in sorted(links):
        problems.append("unsafe link or reparse point in dossier: %s" % rel)
    return problems


def check_invariants(manifest, dossier=None):
    problems = []
    if manifest.get("schema") != DOSSIER_SCHEMA:
        problems.append("unexpected dossier schema: %r" % manifest.get("schema"))
    inv = manifest.get("invariants")
    if inv is None:
        inv = {}
    elif not isinstance(inv, dict):
        problems.append("invariants is not an object")
        inv = {}
    if inv.get("source_repository_mutated") is not False:
        problems.append("source_repository_mutated is not false")
    if inv.get("recommendation_only") is not True:
        problems.append("recommendation_only is not true")
    before, after = inv.get("fingerprint_before"), inv.get("fingerprint_after")
    if isinstance(before, dict) and isinstance(after, dict):
        # The dossier builder records the full fingerprint object (head,
        # symbolic ref and refs), not a string.  Compare structurally so a
        # clean dossier is not rejected for the correct evidence shape.
        if not before or not after:
            problems.append("source fingerprint evidence is missing")
        elif before != after:
            problems.append("source fingerprint changed between before and after")
    elif not isinstance(before, str) or not before or not isinstance(after, str) or not after:
        problems.append("source fingerprint evidence is missing")
    elif before != after:
        problems.append("source fingerprint changed between before and after")
    rest = manifest.get("restoration")
    if rest is None:
        rest = {}
    elif not isinstance(rest, dict):
        problems.append("restoration is not an object")
        rest = {}
    if rest.get("auto_merge") is not False or rest.get("auto_delete") is not False:
        problems.append("automatic merge or delete is not disabled")
    analysis = manifest.get("analysis")
    if analysis is None:
        analysis = {}
    elif not isinstance(analysis, dict):
        problems.append("analysis is not an object")
        analysis = {}
    if analysis.get("success") is not True:
        problems.append("analysis was not successful")
    if dossier is not None:
        # The manifest files inventory is not self-authenticating.  The
        # exhibit digest is a second record inside it, and evaluate() also
        # re-renders the exhibit from the live repository and evidence bundle
        # and requires that output to match both the recorded digest and the
        # exhibit bytes.  Editing the exhibit alone is therefore caught even
        # when the manifest hashes are updated consistently.
        exhibit = Path(dossier) / "exhibit.html"
        digest = analysis.get("exhibit_sha256")
        size = analysis.get("exhibit_bytes")
        if not isinstance(digest, str) or not digest:
            problems.append("analysis exhibit digest is missing")
        elif not exhibit.is_file() or exhibit.is_symlink():
            problems.append("analysis exhibit is missing or not a regular file")
        elif _sha256(exhibit) != digest:
            problems.append("analysis exhibit digest does not match exhibit.html")
        elif (not isinstance(size, int) or isinstance(size, bool) or
                exhibit.stat().st_size != size):
            problems.append("analysis exhibit size does not match analysis")
    return problems


def _rederive(repo, bundle, baseline, timeout):
    tool = TOOLS / "recoverable_run.py"
    try:
        proc = winhide.run(
            [sys.executable, str(tool), "--repo", str(repo), "--bundle", str(bundle),
             "--baseline", baseline, "--verify"],
            cwd=str(TOOLS), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, "%s: %s" % (type(exc).__name__, exc)
    detail = ((proc.stdout or "") + (proc.stderr or "")).strip()[-1200:]
    return proc.returncode == 0, detail


def _rerender_exhibit(repo, bundle, timeout):
    """Render the exhibit from the live repo and bundle; return bytes or error."""
    try:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "exhibit.html"
            proc = winhide.run(
                [sys.executable, str(TOOLS / "render_evidence_brief.py"),
                 "--repo", str(repo), "--bundle", str(bundle), "--out", str(out)],
                cwd=str(TOOLS), capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=timeout)
            if proc.returncode != 0:
                detail = ((proc.stdout or "") + (proc.stderr or "")).strip()[-800:]
                return None, detail
            return out.read_bytes(), ""
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "%s: %s" % (type(exc).__name__, exc)


def evaluate(dossier, repo=None, baseline=None, timeout=900.0):
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or
            not math.isfinite(timeout) or timeout <= 0):
        raise GateError("timeout must be a positive finite number")
    dossier = Path(dossier).resolve()
    manifest = _load(dossier / "manifest.json")
    manifest_problems = check_manifest(dossier, manifest)
    invariant_problems = check_invariants(manifest, dossier)
    problems = list(manifest_problems) + list(invariant_problems)
    recorded = manifest.get("repository")
    if not isinstance(recorded, dict):
        problems.append("repository is not an object")
        recorded = {}
    recorded_repo = recorded.get("root")
    target = None
    try:
        if repo:
            target = Path(repo).resolve()
        elif (isinstance(recorded_repo, str) and recorded_repo.strip()
              and "\x00" not in recorded_repo):
            target = Path(recorded_repo).resolve()
        else:
            problems.append("repository is not recorded")
    except (OSError, ValueError) as exc:
        problems.append("repository path is unusable: %s" % exc)
    recorded_base = recorded.get("baseline")
    if not isinstance(recorded_base, str) or not recorded_base.strip():
        recorded_base = "main"
    chosen_base = baseline or recorded_base
    checks = {"manifest": not manifest_problems,
              "invariants": not invariant_problems,
              "rederivation": False}
    detail = ""
    if target is None:
        pass
    elif not target.is_dir():
        problems.append("repository not found: %s" % target)
    elif not problems:
        started = time.time()
        ok, detail = _rederive(target, dossier / "analysis" / "evidence", chosen_base, timeout)
        checks["rederivation"] = ok
        detail = "%s (%.1fs)" % (detail, time.time() - started)
        if not ok:
            problems.append("evidence no longer re-derives from the live repository")
        else:
            rendered, rerender_detail = _rerender_exhibit(
                target, dossier / "analysis" / "evidence", timeout)
            if rendered is None:
                problems.append("dossier exhibit re-render failed: %s" % rerender_detail)
            else:
                analysis = manifest.get("analysis")
                expected = analysis.get("exhibit_sha256") if isinstance(analysis, dict) else None
                if hashlib.sha256(rendered).hexdigest() != expected:
                    problems.append("dossier exhibit does not match re-rendered evidence exhibit")
                else:
                    try:
                        current = (dossier / "exhibit.html").read_bytes()
                    except OSError as exc:
                        problems.append("dossier exhibit is unreadable: %s" % exc)
                    else:
                        if rendered != current:
                            problems.append("dossier exhibit differs from re-rendered evidence exhibit")
    return {
        "schema": SCHEMA,
        "passed": not problems,
        "dossier": str(dossier),
        "repository": str(target) if target is not None else None,
        "baseline": chosen_base,
        "checks": checks,
        "problems": problems,
        "detail": detail,
        "mutates_repository": False,
    }

def main(argv=None):
    parser = argparse.ArgumentParser(prog="ci_gate.py")
    parser.add_argument("--dossier", required=True, type=Path)
    parser.add_argument("--repo", type=Path, default=None,
                        help="live repository path if the dossier moved")
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args(argv)
    try:
        result = evaluate(args.dossier, args.repo, args.baseline, args.timeout)
    except GateError as exc:
        print(json.dumps({"schema": SCHEMA, "passed": False, "error": str(exc)},
                         indent=2, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
