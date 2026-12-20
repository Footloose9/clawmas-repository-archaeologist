"""Validate an ordered, human-selected patch series in a disposable clone.

A cross-branch synthesis names branches that are independent candidates for
manual recovery.  This module takes the next step a reviewer usually wants:
apply a chosen order of those branches to a throwaway clone, one commit per
branch, and run an optional check command after every step.  The first
conflict or failed check stops the series; only the validated prefix is kept.

The source repository is never written to.  It is fingerprinted before and
after, and the clone is removed when the run ends.  A passing series is a
review artifact, not authority: nothing is merged, deleted or pushed in the
source, and auto-merge/auto-delete flags remain false.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import winhide
import restoration_architect as ra

SCHEMA = "clawmas.archaeologist.patch-series.v1"
SYNTHESIS_SCHEMA = "clawmas.archaeologist.branch-synthesis.v1"
GIT = ra.GIT


class SeriesError(ValueError):
    """Raised when a series request cannot be attempted safely."""


def load_synthesis(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise SeriesError("cannot read synthesis: %s" % exc) from exc
    except ValueError as exc:
        raise SeriesError("synthesis is not valid JSON: %s" % exc) from exc
    if data.get("schema") != SYNTHESIS_SCHEMA:
        raise SeriesError("expected %s, got %r" % (SYNTHESIS_SCHEMA, data.get("schema")))
    if not isinstance(data.get("branches"), list) or not data.get("baseline_head"):
        raise SeriesError("synthesis lacks branches or baseline_head")
    return data


def _slug(name):
    return ra._slug(name)


def _check(clone, check, timeout):
    if not check:
        return None
    try:
        run = winhide.run(list(check), cwd=str(clone), capture_output=True, text=True,
                          timeout=timeout)
        return {"command": list(check), "rc": run.returncode, "ok": run.returncode == 0,
                "stdout_tail": (run.stdout or "")[-600:],
                "stderr_tail": (run.stderr or "")[-600:]}
    except FileNotFoundError as exc:
        return {"command": list(check), "rc": None, "ok": False,
                "error": "validation command unavailable: %s" % exc}
    except subprocess.TimeoutExpired:
        return {"command": list(check), "rc": None, "ok": False,
                "error": "validation timed out after %ss" % timeout}


def _write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_series(repo, synthesis, branches, output, *, branch="restoration/series",
                 check=None, timeout=120.0):
    """Try an ordered branch series in a disposable clone; return its manifest."""
    repo = Path(repo).resolve(strict=True)
    output = Path(output).absolute()
    if output == repo or repo in output.parents or output in repo.parents:
        raise SeriesError("output must be separate from source")
    if output.exists():
        raise SeriesError("output already exists: %s" % output)
    if not branch.startswith("restoration/"):
        raise SeriesError("series branch must live under restoration/")
    if not branches:
        raise SeriesError("at least one branch is required")
    if len(set(branches)) != len(branches):
        raise SeriesError("branch names in the series must be unique")
    rows = {row.get("branch"): row for row in synthesis.get("branches", [])}
    selected = []
    for name in branches:
        row = rows.get(name)
        if row is None:
            raise SeriesError("branch %r is absent from the synthesis" % name)
        if row.get("disposition") != "restoration_candidate":
            raise SeriesError(
                "branch %r is %r, not an independent restoration_candidate; "
                "resolve its cluster before including it" % (name, row.get("disposition")))
        head = row.get("head")
        if not isinstance(head, str) or len(head) != 40:
            raise SeriesError("branch %r lacks a full commit head" % name)
        selected.append((name, head))

    baseline = synthesis.get("baseline_head")
    baseline_date = ra._git(repo, "show", "-s", "--format=%cI", baseline).stdout.decode().strip()
    before_digest, before_head = ra._fingerprint(repo)
    output.mkdir(parents=True, exist_ok=False)
    stage = Path(tempfile.mkdtemp(prefix="patch-series-"))
    clone = stage / "clone"
    started = time.time()
    steps = []
    validated_head = baseline
    validated = []
    halted = None
    commit_env = {"GIT_AUTHOR_DATE": baseline_date, "GIT_COMMITTER_DATE": baseline_date}
    try:
        result = winhide.run([GIT, "clone", "--quiet", "--no-hardlinks", "--no-checkout",
                              str(repo), str(clone)], capture_output=True,
                             env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), timeout=300)
        if result.returncode != 0:
            raise SeriesError("clone failed: " + ra._decode(result.stderr).strip()[:300])
        for key, value in (("user.name", "Restoration Architect"),
                           ("user.email", "restoration-architect@local.invalid"),
                           ("commit.gpgsign", "false"), ("tag.gpgsign", "false")):
            ra._git(clone, "config", key, value)
        ra._git(clone, "checkout", "--quiet", "-B", branch, baseline)
        for index, (name, head) in enumerate(selected, 1):
            base = {"order": index, "branch": name, "head": head, "status": "not_attempted"}
            if halted:
                steps.append(base)
                continue
            merge = ra._git(clone, "merge", "--no-ff", "--no-commit", "--no-edit", head,
                            env=commit_env, check=False)
            conflicts = sorted(ra._decode(x) for x in ra._git(
                clone, "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if x)
            detail = (ra._decode(merge.stdout) + ra._decode(merge.stderr)).strip()[-600:]
            if merge.returncode != 0 or conflicts:
                ra._git(clone, "merge", "--abort", check=False)
                ra._git(clone, "reset", "--hard", "--quiet", validated_head, check=False)
                base.update(status="conflict", conflicts=conflicts, detail=detail)
                halted = {"step": index, "branch": name, "reason": "conflict"}
                steps.append(base)
                continue
            commit = ra._git(clone, "commit", "--quiet", "-m", "Series: %s" % name,
                             "-m", "Validated in a disposable clone; source untouched.",
                             env=commit_env, check=False)
            if commit.returncode != 0:
                ra._git(clone, "reset", "--hard", "--quiet", validated_head, check=False)
                base.update(status="conflict", detail=(ra._decode(commit.stderr)).strip()[-600:])
                halted = {"step": index, "branch": name, "reason": "commit_failed"}
                steps.append(base)
                continue
            step_head = ra._decode(ra._git(clone, "rev-parse", "HEAD").stdout).strip()
            check_result = _check(clone, check, timeout)
            if check_result is not None and not check_result["ok"]:
                ra._git(clone, "reset", "--hard", "--quiet", validated_head, check=False)
                base.update(status="check_failed", commit=step_head, check=check_result)
                halted = {"step": index, "branch": name, "reason": "check_failed"}
                steps.append(base)
                continue
            patch = ra._git(clone, "format-patch", "-1", "--stdout", step_head).stdout
            patch_rel = "steps/%02d-%s.patch" % (index, _slug(name))
            _write_text(Path(output) / patch_rel, patch.decode("utf-8", "replace"))
            base.update(status="verified" if check_result else "merged", commit=step_head,
                        check=check_result, patch=patch_rel)
            steps.append(base)
            validated_head = step_head
            validated.append(name)
        cumulative = ra._git(clone, "diff", "--binary", baseline, validated_head).stdout
        _write_text(Path(output) / "series.patch", cumulative.decode("utf-8", "replace"))
        _write_text(Path(output) / "series.mbox",
                    ra._git(clone, "format-patch", "--stdout", baseline + ".." + validated_head).stdout.decode("utf-8", "replace"))
        clean = not ra._decode(ra._git(clone, "status", "--porcelain").stdout).strip()
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    after_digest, after_head = ra._fingerprint(repo)
    if after_digest != before_digest or after_head != before_head:
        raise RuntimeError("source repository changed during series validation")
    summary = {}
    for step in steps:
        summary[step["status"]] = summary.get(step["status"], 0) + 1
    manifest = {
        "schema": SCHEMA,
        "source_synthesis_schema": synthesis.get("schema"),
        "baseline_head": baseline,
        "baseline_branch": synthesis.get("baseline_branch"),
        "series": {"branch": branch, "requested": list(branches),
                   "validated": validated, "head": validated_head,
                   "patch": "series.patch", "mbox": "series.mbox",
                   "clean_working_tree": clean},
        "steps": steps,
        "halted": halted,
        "series_ok": len(validated) == len(branches),
        "summary": summary,
        "invariants": {
            "source_repository_mutated": False,
            "source_fingerprint_before": before_digest,
            "source_fingerprint_after": after_digest,
            "source_head_before": before_head,
            "source_head_after": after_head,
            "trial_state": "disposable_clone_removed_after_validation",
            "auto_merge_in_source": False,
            "auto_delete_in_source": False,
            "human_application_required": True,
            "mutates_repository": False,
        },
        "seconds": round(time.time() - started, 2),
    }
    _write_text(output / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    _write_text(output / "SERIES.md", render_markdown(manifest))
    return manifest


def render_markdown(manifest):
    inv = manifest["invariants"]
    lines = ["# Patch series validation", "",
             "- Baseline: `%s`" % manifest["baseline_head"],
             "- Requested: %s" % ", ".join("`%s`" % b for b in manifest["series"]["requested"]),
             "- Validated prefix: %s" % (", ".join("`%s`" % b for b in manifest["series"]["validated"]) or "none"),
             "- Series applies cleanly: %s" % ("yes" if manifest["series_ok"] else "no"),
             "- Source repository mutated: no (fingerprint `%s...` unchanged)" % inv["source_fingerprint_before"][:16],
             "- Human application required: yes", "",
             "| Step | Branch | Status | Detail |", "| ---: | --- | --- | --- |"]
    for step in manifest["steps"]:
        detail = ""
        if step.get("conflicts"):
            detail = "conflicts: " + ", ".join(step["conflicts"])
        elif step.get("check"):
            detail = "check rc=%s" % step["check"].get("rc")
        lines.append("| %d | `%s` | %s | %s |" % (
            step["order"], step["branch"], step["status"], detail))
    if manifest.get("halted"):
        lines += ["", "Halted at step %d (`%s`): %s." % (
            manifest["halted"]["step"], manifest["halted"]["branch"], manifest["halted"]["reason"])]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Validate an ordered patch series in a disposable clone.")
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--synthesis", required=True, type=Path)
    p.add_argument("--branch", action="append", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--series-branch", default="restoration/series")
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("--check", nargs=argparse.REMAINDER, default=None, metavar="ARG")
    a = p.parse_args(argv)
    try:
        manifest = build_series(a.repo, load_synthesis(a.synthesis), a.branch, a.out,
                                branch=a.series_branch, check=a.check, timeout=a.timeout)
    except (SeriesError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps({"schema": SCHEMA, "series_ok": manifest["series_ok"],
                      "summary": manifest["summary"], "halted": manifest["halted"],
                      "mutates_repository": False}, sort_keys=True))
    return 0 if manifest["series_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
