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
import math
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
    if not isinstance(data, dict):
        raise SeriesError("synthesis must be a JSON object")
    if data.get("schema") != SYNTHESIS_SCHEMA:
        raise SeriesError("expected %s, got %r" % (SYNTHESIS_SCHEMA, data.get("schema")))
    if not isinstance(data.get("branches"), list) or not isinstance(data.get("baseline_head"), str) or not data.get("baseline_head"):
        raise SeriesError("synthesis lacks branches or baseline_head")
    return data


def _slug(name):
    return ra._slug(name)


def _unique(prefix, used):
    candidate = prefix
    counter = 2
    while candidate in used:
        candidate = "%s-%d" % (prefix, counter)
        counter += 1
    used.add(candidate)
    return candidate


def _clean_clone(clone):
    """Return the disposable clone to a pristine tree, removing check side effects."""
    ra._git(clone, "reset", "--hard", "--quiet", check=False)
    ra._git(clone, "clean", "-fdq", check=False)


def _check(clone, check, timeout):
    if not check:
        return None
    try:
        run = winhide.run(list(check), cwd=str(clone), capture_output=True,
                          timeout=timeout, env=ra._clean_git_env())
        return {"command": list(check), "rc": run.returncode, "ok": run.returncode == 0,
                "stdout_tail": ra._decode(run.stdout or b"")[-600:],
                "stderr_tail": ra._decode(run.stderr or b"")[-600:]}
    except OSError as exc:
        return {"command": list(check), "rc": None, "ok": False,
                "error": "validation command unavailable: %s" % exc}
    except subprocess.TimeoutExpired:
        return {"command": list(check), "rc": None, "ok": False,
                "error": "validation timed out after %ss" % timeout}


def _write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_bytes(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def build_series(repo, synthesis, branches, output, *, branch="restoration/series",
                 check=None, timeout=120.0):
    """Try an ordered branch series in a disposable clone; return its manifest."""
    repo = Path(repo).resolve(strict=True)
    output = ra._resolve_new_path(output)
    if output == repo or repo in output.parents or output in repo.parents:
        raise SeriesError("output must be separate from source")
    if output.exists():
        raise SeriesError("output already exists: %s" % output)
    if not branch.startswith("restoration/") or not ra._valid_branch_name(branch):
        raise SeriesError("series branch must live under restoration/ and be a valid ref name")
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or
            not math.isfinite(timeout) or timeout <= 0):
        raise SeriesError("timeout must be a positive finite number")
    if (isinstance(check, (list, tuple)) and len(check) == 0) or check == "":
        raise SeriesError("validation command must not be empty")
    if not isinstance(branches, (list, tuple)) or not branches:
        raise SeriesError("at least one branch is required")
    if any(not ra._valid_branch_name(name) for name in branches):
        raise SeriesError("branch names in the series must be valid ref names")
    if len(set(branches)) != len(branches):
        raise SeriesError("branch names in the series must be unique")
    rows = {}
    for row in synthesis.get("branches", []):
        if not isinstance(row, dict) or not isinstance(row.get("branch"), str):
            raise SeriesError("synthesis contains a malformed branch row")
        if row["branch"] in rows:
            raise SeriesError("synthesis contains duplicate branch rows: %r" % row["branch"])
        rows[row["branch"]] = row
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
        if not ra._is_full_head(head):
            raise SeriesError("branch %r lacks a full commit head" % name)
        selected.append((name, head))

    baseline = synthesis.get("baseline_head")
    if not ra._is_full_head(baseline):
        raise SeriesError("synthesis baseline_head is not a full commit head")
    for label, oid in [("baseline_head", baseline)] + [("branch %r head" % n, h) for n, h in selected]:
        exists = ra._git(repo, "cat-file", "-e", oid + "^{commit}", check=False)
        if exists.returncode != 0:
            raise SeriesError("%s is not an available commit in the source repository" % label)
    baseline_date = ra._git(repo, "show", "-s", "--format=%cI", baseline).stdout.decode().strip()
    before_digest, before_head = ra._fingerprint(repo)
    stage = Path(tempfile.mkdtemp(prefix="patch-series-"))
    staged = stage / "out"
    clone = stage / "clone"
    started = time.time()
    steps = []
    used_patch_names = {"series.patch", "series.mbox"}
    validated_head = baseline
    validated = []
    halted = None
    commit_env = {"GIT_AUTHOR_DATE": baseline_date, "GIT_COMMITTER_DATE": baseline_date}
    try:
        result = winhide.run([GIT, "clone", "--quiet", "--no-hardlinks", "--no-checkout",
                              str(repo), str(clone)], capture_output=True,
                             env=ra._clean_git_env(), timeout=300)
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
            contained = ra._git(
                clone, "merge-base", "--is-ancestor", head, validated_head,
                check=False).returncode == 0
            if contained:
                # The branch is already in the integrated history (for example
                # a parent branch after its descendant was merged).  Record it
                # as satisfied instead of running an empty merge/commit.
                base.update(status="already_contained")
                validated.append(name)
                steps.append(base)
                continue
            branch_merges = ra._decode(
                ra._git(clone, "rev-list", "--merges", baseline + ".." + head).stdout
            ).split()
            if branch_merges:
                # A selected branch that already contains a merge has a merge
                # commit whose resolution format-patch would drop.  Refuse the
                # step instead of emitting a lossy series.mbox.
                base.update(status="merge_head",
                            detail="branch contains %d merge commit(s); "
                                   "format-patch mbox would omit merge resolution" %
                                   len(branch_merges))
                halted = {"step": index, "branch": name, "reason": "merge_head"}
                steps.append(base)
                continue
            merge = ra._git(clone, "merge", "--no-ff", "--no-commit", "--no-edit", head,
                            env=commit_env, check=False)
            conflicts = ra._names(clone, "--diff-filter=U")
            detail = (ra._decode(merge.stdout) + ra._decode(merge.stderr)).strip()[-600:]
            if merge.returncode != 0 or conflicts:
                ra._git(clone, "merge", "--abort", check=False)
                _clean_clone(clone)
                base.update(status="conflict", conflicts=conflicts, detail=detail)
                halted = {"step": index, "branch": name, "reason": "conflict"}
                steps.append(base)
                continue
            commit = ra._git(clone, "commit", "--quiet", "--no-verify", "-m", "Series: %s" % name,
                             "-m", "Validated in a disposable clone; source untouched.",
                             env=commit_env, check=False)
            if commit.returncode != 0:
                _clean_clone(clone)
                base.update(status="commit_failed",
                            detail=(ra._decode(commit.stderr)).strip()[-600:])
                halted = {"step": index, "branch": name, "reason": "commit_failed"}
                steps.append(base)
                continue
            step_head = ra._decode(ra._git(clone, "rev-parse", "HEAD").stdout).strip()
            check_result = _check(clone, check, timeout)
            if check_result is not None and not check_result["ok"]:
                _clean_clone(clone)
                base.update(status="check_failed", commit=step_head, check=check_result)
                halted = {"step": index, "branch": name, "reason": "check_failed"}
                steps.append(base)
                continue
            if check_result is not None:
                # A check may create or modify files; discard those side effects so
                # the next step starts from exactly the committed validated state.
                _clean_clone(clone)
                if ra._decode(ra._git(clone, "rev-parse", "HEAD").stdout).strip() != step_head:
                    raise SeriesError("disposable clone changed unexpectedly after validation")
            # Diff the whole step, not just the merge commit: format-patch -1 on a
            # --no-ff merge emits only the branch tip and would silently drop commits.
            patch = ra._git(clone, "diff", "--binary", "--no-ext-diff", "--no-textconv",
                            validated_head, step_head).stdout
            patch_rel = _unique("steps/%02d-%s.patch" % (index, _slug(name)), used_patch_names)
            _write_bytes(staged / patch_rel, patch)
            base.update(status="verified" if check_result else "merged", commit=step_head,
                        check=check_result, patch=patch_rel)
            steps.append(base)
            validated_head = step_head
            validated.append(name)
        cumulative = ra._git(clone, "diff", "--binary", baseline, validated_head).stdout
        complete = halted is None and len(validated) == len(branches)
        _write_bytes(staged / "series.patch", cumulative)
        if complete:
            _write_bytes(staged / "series.mbox",
                         ra._git(clone, "format-patch", "--stdout", baseline + ".." + validated_head).stdout)
        clean = not ra._decode(ra._git(clone, "status", "--porcelain").stdout).strip()
        after_digest, after_head = ra._fingerprint(repo)
        if after_digest != before_digest or after_head != before_head:
            raise SeriesError("source repository changed during series validation")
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
                       "patch": "series.patch",
                       "mbox": "series.mbox" if complete else None,
                       "complete": complete,
                       "clean_working_tree": clean},
            "steps": steps,
            "halted": halted,
            "series_ok": complete,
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
        _write_text(staged / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        _write_text(staged / "SERIES.md", render_markdown(manifest))
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.mkdir(parents=False, exist_ok=False)
        except FileExistsError as exc:
            raise SeriesError("output already exists: %s" % output) from exc
        try:
            shutil.copytree(staged, output, dirs_exist_ok=True)
        except BaseException:
            shutil.rmtree(output, ignore_errors=True)
            raise
        return manifest
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def render_markdown(manifest):
    inv = manifest["invariants"]
    lines = ["# Patch series validation", "",
             f"- Baseline: {ra._md_code(manifest['baseline_head'])}",
             "- Requested: %s" % (", ".join(ra._md_code(b) for b in manifest["series"]["requested"]) or "none"),
             "- Validated prefix: %s" % (", ".join(ra._md_code(b) for b in manifest["series"]["validated"]) or "none"),
             "- Series applies cleanly: %s" % ("yes" if manifest["series_ok"] else "no"),
             f"- Source repository mutated: no (fingerprint {ra._md_code(str(inv['source_fingerprint_before'])[:16] + '...')} unchanged)",
             "- Human application required: yes", "",
             "| Step | Branch | Status | Detail |", "| ---: | --- | --- | --- |"]
    for step in manifest["steps"]:
        detail = ""
        if step.get("conflicts"):
            detail = "conflicts: " + ", ".join(ra._md_code(p) for p in step["conflicts"])
        elif step.get("check"):
            detail = "check rc=%s" % ra._md_text(step["check"].get("rc"))
        lines.append("| %d | %s | %s | %s |" % (
            step["order"], ra._md_code(step["branch"]), ra._md_text(step["status"]), detail))
    if manifest.get("halted"):
        lines += ["", "Halted at step %d (%s): %s." % (
            manifest["halted"]["step"], ra._md_code(manifest["halted"]["branch"]),
            ra._md_text(manifest["halted"]["reason"]))]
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
    if a.check is not None and len(a.check) == 0:
        print("error: --check requires a command", file=sys.stderr)
        return 2
    try:
        manifest = build_series(a.repo, load_synthesis(a.synthesis), a.branch, a.out,
                                branch=a.series_branch, check=a.check, timeout=a.timeout)
    except (SeriesError, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps({"schema": SCHEMA, "series_ok": manifest["series_ok"],
                      "summary": manifest["summary"], "halted": manifest["halted"],
                      "mutates_repository": False}, sort_keys=True))
    return 0 if manifest["series_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
