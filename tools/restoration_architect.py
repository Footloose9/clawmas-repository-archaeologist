"""Distil a verified archaeology bundle into a restoration plan (the Yang).

The census records fossils: branches, ancestry, unique commits and content
differences outside the baseline.  The restoration architect consumes that
committed evidence, refuses to act unless the bundle re-verifies against the
live repository, and turns each fossil into a disposition plus, where the
evidence supports it, an executable candidate patch.

All trial integration happens in a disposable clone under a private
temporary directory.  The examined repository is never written to, merged,
reset or pruned; its refs and working-tree state are fingerprinted before
and after and must match.  Nothing here authorizes automatic merging or
deletion in the source repository: conflicts, parallel alternatives and
content-equivalent duplicates are reported for human resolution.
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import winhide
import sys
import tempfile
import time
from pathlib import Path

from recoverable_run import committed_bundle_path, verify_bundle

SCHEMA = "clawmas.archaeologist.restoration.v1"
def _git_executable():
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


GIT = _git_executable()
ARCHIVE_GATES = ("NO_RECOVERY_REQUIRED_BY_ANCESTRY", "REVIEW_HISTORY_ONLY")


def _clean_git_env():
    """Build a Git environment insulated from inherited redirection and config."""
    base = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    base.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1",
    })
    return base


def _names(cwd, *args):
    """Return exact NUL-delimited change paths; never split filenames on whitespace."""
    raw = _git(cwd, "diff", "-z", "--name-only", *args).stdout
    return sorted(x for x in _decode(raw).split("\0") if x)


def _git(cwd, *args, env=None, check=True):
    full_env = _clean_git_env()
    if env:
        full_env.update(env)
    label = "git " + " ".join(args[:3])
    try:
        result = winhide.run([GIT, "-c", "safe.directory=*", "-c", "core.autocrlf=false",
                              "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                              "-C", str(cwd), *args], capture_output=True,
                             env=full_env, timeout=180)
    except subprocess.TimeoutExpired as exc:
        raise ValueError(label + " timed out after 180s") from exc
    except OSError as exc:
        raise ValueError(label + " could not start: %s" % exc) from exc
    if check and result.returncode != 0:
        raise ValueError(label + " failed: " +
                         result.stderr.decode("utf-8", "replace").strip()[:300])
    return result


def _working_tree_entries(repo, status):
    """Hash untracked file contents named by porcelain-v1 -z status output."""
    entries = []
    tokens = status.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if len(token) < 4 or token[2:3] != b" ":
            continue
        code = token[:2]
        path_bytes = token[3:]
        if b"R" in code or b"C" in code:
            index += 1  # skip the original path that follows a rename/copy record
        if code != b"??":
            continue
        rel = os.fsdecode(path_bytes)
        target = Path(repo) / rel
        try:
            if target.is_symlink():
                payload = os.fsencode(os.readlink(target))
                entries.append(b"link\0" + path_bytes + b"\0" + hashlib.sha256(payload).hexdigest().encode())
            elif target.is_file():
                hasher = hashlib.sha256()
                with open(target, "rb") as handle:
                    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                        hasher.update(chunk)
                entries.append(b"file\0" + path_bytes + b"\0" + hasher.hexdigest().encode())
            else:
                entries.append(b"other\0" + path_bytes)
        except OSError as exc:
            entries.append(b"error\0" + path_bytes + b"\0" + type(exc).__name__.encode())
    return entries


def _fingerprint(repo):
    """Digest refs, HEAD, status, tracked diffs and untracked contents."""
    refs = _git(repo, "for-each-ref", "--format=%(refname) %(objectname)").stdout
    head = _git(repo, "rev-parse", "HEAD").stdout
    status = _git(repo, "status", "--porcelain", "-z", "--untracked-files=all").stdout
    tracked = _git(repo, "diff", "--binary", "--no-ext-diff", "--no-textconv", "HEAD").stdout
    working = b"\0".join(_working_tree_entries(repo, status))
    parts = [b"refs\0" + refs, b"head\0" + head, b"status\0" + status,
             b"diff\0" + tracked, b"untracked\0" + working]
    digest = hashlib.sha256(b"\0".join(parts)).hexdigest()
    return digest, head.decode().strip()


def _slug(name):
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name)).strip("._") or "branch"
    return clean[:80]


def _is_full_head(value):
    """True for a full SHA-1 or SHA-256 object name (never an option)."""
    return isinstance(value, str) and bool(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value))


def _valid_branch_name(name):
    """Conservative Git branch-name check before passing it to checkout -B."""
    if not isinstance(name, str) or not name or name.startswith("-"):
        return False
    if name.endswith(("/", ".", ".lock")) or "//" in name or ".." in name or "@{" in name:
        return False
    return not bool(re.search(r"[\x00-\x20\x7f~^:?*\[\\]", name))


def _resolve_new_path(path):
    """Resolve symlinks in the existing prefix of a path that may not exist yet."""
    absolute = Path(os.path.normpath(str(Path(path).absolute())))
    parts = []
    current = absolute
    while not current.exists():
        if current.parent == current:
            break
        parts.append(current.name)
        current = current.parent
    base = current.resolve(strict=True) if current.exists() else current
    return base.joinpath(*reversed(parts))


def _claim_patch_name(used, base):
    """Return a unique patch filename, preserving the first claimant's name."""
    stem = base[:-6] if base.endswith(".patch") else base
    name = base if base.endswith(".patch") else base + ".patch"
    n = 2
    while name in used:
        name = f"{stem}-{n}.patch"
        n += 1
    used.add(name)
    return name


def _candidate_diff(clone_dir, baseline_head, head):
    """Return the merge base and the patch that isolates a candidate's own work.

    A candidate branch is often behind the baseline (for example a maintenance
    branch branched from an older release).  A two-dot diff against the
    baseline then emits the reverse of every baseline commit, producing a
    megabyte patch for one small branch.  The merge base keeps the candidate
    patch to the branch's own changes and makes it reviewable.
    """
    base = _git(clone_dir, "merge-base", baseline_head, head, check=False).stdout.decode(
        "utf-8", "replace").strip()
    if not base:
        # Unrelated histories have no merge base.  Diffing against the
        # baseline would delete every baseline file and present that as the
        # branch's work, so refuse to produce a candidate patch.
        return None, b""
    patch = _git(clone_dir, "diff", "--binary", "--no-ext-diff", base, head).stdout
    return base, patch


def _decode(raw):
    return raw.decode("utf-8", "replace")


def _abort_merge(sandbox, previous_head):
    _git(sandbox, "merge", "--abort", check=False)
    if _git(sandbox, "status", "--porcelain").stdout.strip():
        _git(sandbox, "reset", "--hard", "--quiet", previous_head)
        _git(sandbox, "clean", "-fdq")


def _alternative_branches(report):
    """Branches sharing cross-branch-equivalent content with another branch."""
    baseline = report.get("baseline_branch")
    mapping = {}
    for group in report.get("cross_branch_content_equivalence", []):
        names = sorted({o.get("branch") for o in group.get("occurrences", [])
                        if o.get("branch") and o.get("branch") != baseline})
        if len(names) > 1:
            for name in names:
                mapping.setdefault(name, []).append({
                    "sha256": group.get("sha256"),
                    "branches": names,
                    "interchangeability_proven": bool(group.get("interchangeability_proven")),
                })
    return mapping


def _deletions_are_relocations(record):
    """True when every deletion is the source of an exact-content relocation."""
    deleted = set(record.get("missing_from_branch_tree") or [])
    if not deleted:
        return True
    sources = {item.get("from_path") for item in
               (record.get("exact_content_relocation_candidates") or [])}
    return bool(sources) and deleted <= sources


def _classify(record, alternatives):
    """Return (disposition, reason, review_flags) from the report record alone."""
    gate = record.get("recovery_review_gate")
    classification = record.get("classification")
    changes = record.get("observed_file_changes", [])
    unique = record.get("branch_unique_commit_ids", [])
    statuses = [c.get("status") for c in changes]
    if gate in ARCHIVE_GATES or classification == "same_tree_as_baseline":
        if gate == "NO_RECOVERY_REQUIRED_BY_ANCESTRY":
            return "archive_no_restoration", "ancestry_requires_no_recovery", []
        if gate == "REVIEW_HISTORY_ONLY":
            return "archive_no_restoration", "history_already_reverted_in_baseline", []
        return "archive_no_restoration", "tree_matches_baseline", []
    if gate == "MANUAL_REVIEW_OF_UNRELATED_HISTORY":
        # No merge base exists, so any diff against the baseline is not the
        # branch's work.  Keep it a human choice and emit no baseline-wiping
        # candidate patch.
        return ("candidate_for_human_choice", "unrelated_history_requires_review",
                ["unrelated_history"])
    if changes and all(status == "content_already_in_baseline" for status in statuses) \
            and _deletions_are_relocations(record):
        if record.get("exact_content_relocation_candidates"):
            return ("archive_content_equivalent",
                    "content_already_present_at_another_path", ["rename_intent_unproven"])
        return ("archive_content_equivalent", "duplicate_content_already_in_baseline", [])
    if gate == "MANUAL_REVIEW_INCOMPLETE_HISTORY":
        return ("candidate_for_human_choice", "incomplete_history_requires_review",
                ["incomplete_history"])
    if not unique:
        return "archive_no_restoration", "no_branch_unique_commits", []
    if record.get("branch") in alternatives:
        flags = ["parallel_alternative_requires_human_choice"]
        if not all(alt.get("interchangeability_proven") for alt in alternatives[record["branch"]]):
            flags.append("interchangeability_unproven")
        return "candidate_for_human_choice", "cross_branch_content_equivalence", flags
    if gate != "MANUAL_REVIEW_OF_UNMERGED_HISTORY":
        return "candidate_for_human_choice", "unrecognized_review_gate", ["unrecognized_gate"]
    return "restoration_candidate", "unique_commits_absent_from_baseline", []


def _trial_merge(sandbox, head, subject, body, commit_env, previous_head):
    """Merge a branch head in the clone; return (status, detail, conflicts)."""
    result = _git(sandbox, "merge", "--no-ff", "--no-commit", "--no-edit", head,
                  env=commit_env, check=False)
    conflicts = _names(sandbox, "--diff-filter=U")
    text = (_decode(result.stdout) + _decode(result.stderr)).strip()
    if result.returncode != 0 or conflicts:
        _abort_merge(sandbox, previous_head)
        return "conflict", text[-400:], sorted(conflicts)
    commit = _git(sandbox, "commit", "--no-verify", "-m", subject, "-m", body, env=commit_env, check=False)
    if commit.returncode != 0:
        _abort_merge(sandbox, previous_head)
        return "commit_failed", (_decode(commit.stdout) + _decode(commit.stderr)).strip()[-400:], []
    return "merged", "", []


def build_restoration(repo, bundle_path, output, *, branch="restoration/integrated",
                      check=None, timeout=120.0):
    """Verify the bundle, distil dispositions and write plan artifacts to output.

    Returns the manifest dict.  Raises ValueError when the evidence does not
    verify or the request violates the read-only invariants.
    """
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or
            not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("timeout must be a positive finite number")
    if check is not None and len(list(check)) == 0:
        raise ValueError("validation command must not be empty")
    repo = Path(repo).resolve(strict=True)
    bundle_path = Path(os.path.normpath(str(Path(bundle_path).absolute())))
    output = _resolve_new_path(output)
    if output == repo or repo in output.parents or output in repo.parents:
        raise ValueError("output must be separate from source")
    if output.exists() or output.is_symlink():
        raise ValueError("output already exists: %s" % output)
    if not branch.startswith("restoration/") or not _valid_branch_name(branch):
        raise ValueError("restoration branch must live under restoration/ and be a valid ref name")
    before_digest, before_head = _fingerprint(repo)
    verify_bundle(repo, bundle_path)  # re-derives from the live repo; raises on forgery
    stage = committed_bundle_path(bundle_path)
    if output == stage or stage in output.parents:
        raise ValueError("output must be separate from the evidence bundle")
    report_bytes = (stage / "report.json").read_bytes()
    receipt_bytes = (stage / "receipt.json").read_bytes()
    report = json.loads(report_bytes)
    receipt = json.loads(receipt_bytes)
    report_digest = hashlib.sha256(report_bytes).hexdigest()
    receipt_digest = hashlib.sha256(receipt_bytes).hexdigest()
    for record in report.get("branches", []):
        for flag in ("auto_merge_authorized", "auto_delete_authorized"):
            if record.get(flag) is not False:
                raise ValueError("Bundle authorizes automatic mutation; refusing to restore")
    constraints = report.get("constraints", {})
    if constraints.get("mutates_repository") or constraints.get("merges_branches") or constraints.get("deletes_files"):
        raise ValueError("Bundle declares repository-mutating constraints; refusing to restore")
    baseline_head = report.get("baseline_head")
    if not _is_full_head(baseline_head):
        raise ValueError("Report lacks a valid baseline head")
    baseline_date = _git(repo, "show", "-s", "--format=%cI", baseline_head).stdout.decode().strip()

    sandbox = Path(tempfile.mkdtemp(prefix="restoration-architect-"))
    patches = sandbox / "artifacts" / "patches"
    commit_env = {"GIT_AUTHOR_DATE": baseline_date, "GIT_COMMITTER_DATE": baseline_date}
    started = time.time()
    manifest = None
    try:
        patches.mkdir(parents=True)
        clone = winhide.run([GIT, "clone", "--quiet", "--no-hardlinks", "--no-checkout",
                                str(repo), str(sandbox / "clone")],
                               capture_output=True, env=_clean_git_env(),
                               timeout=300)
        if clone.returncode != 0:
            raise ValueError("sandbox clone failed: " + _decode(clone.stderr).strip()[:300])
        clone_dir = sandbox / "clone"
        for key, value in (("user.name", "Restoration Architect"),
                           ("user.email", "restoration-architect@local.invalid"),
                           ("commit.gpgsign", "false"),
                           ("tag.gpgsign", "false")):
            _git(clone_dir, "config", key, value)
        _git(clone_dir, "checkout", "--quiet", "-B", branch, baseline_head)
        previous_head = baseline_head
        alternatives = _alternative_branches(report)
        entries = []
        integrated = []
        used_patch_names = set()
        for index, record in enumerate(report.get("branches", []), start=1):
            if not isinstance(record, dict):
                raise ValueError("Report branch record is not an object")
            name = record.get("branch", "")
            head = record.get("head", "")
            if not isinstance(name, str) or not name or not _is_full_head(head):
                raise ValueError("Report branch record lacks a valid branch or head")
            gate = record.get("recovery_review_gate")
            disposition, reason, flags = _classify(record, alternatives)
            entry = {
                "branch": name,
                "head": head,
                "classification": record.get("classification"),
                "recovery_review_gate": gate,
                "branch_unique_commit_ids": list(record.get("branch_unique_commit_ids", [])),
                "merge_base": record.get("merge_base"),
                "disposition": disposition,
                "reason": reason,
                "review_flags": flags,
                "patch": None,
                "integration_commit": None,
                "conflict_paths": [],
                "files": [],
            }
            if disposition == "restoration_candidate":
                exists = _git(clone_dir, "cat-file", "-e", head + "^{commit}", check=False)
                if exists.returncode != 0:
                    entry["disposition"] = "unresolvable_head"
                    entry["reason"] = "head_object_missing_in_clone"
                    entries.append(entry)
                    continue
                is_ancestor = _git(clone_dir, "merge-base", "--is-ancestor", head, previous_head,
                                   check=False).returncode == 0
                if is_ancestor:
                    entry["disposition"] = "archive_no_restoration"
                    entry["reason"] = "already_contained_in_integration"
                    entries.append(entry)
                    continue
                subject = f"Restoration Architect: integrate {name}"
                body = "\n".join([
                    f"Source branch: {name}",
                    f"Source head: {head}",
                    f"Archaeology report sha256: {report_digest}",
                    f"Evidence receipt sha256: {receipt_digest}",
                    "Trial integration in a disposable clone. Disposition: restoration_candidate.",
                    "Apply only through owner-reviewed review of the emitted patch.",
                ])
                status, detail, conflicts = _trial_merge(clone_dir, head, subject, body,
                                                         commit_env, previous_head)
                if status == "conflict":
                    entry["disposition"] = "requires_human_merge_resolution"
                    entry["reason"] = "trial_merge_conflict"
                    entry["conflict_paths"] = conflicts
                    entry["detail"] = detail
                elif status != "merged":
                    entry["disposition"] = "requires_human_merge_resolution"
                    entry["reason"] = "trial_merge_commit_failed"
                    entry["detail"] = detail
                else:
                    new_head = _decode(_git(clone_dir, "rev-parse", "HEAD").stdout).strip()
                    entry["integration_commit"] = new_head
                    entry["files"] = _names(clone_dir, previous_head, new_head)
                    patch_name = _claim_patch_name(used_patch_names, f"{index:02d}-{_slug(name)}.patch")
                    (patches / patch_name).write_bytes(
                        _git(clone_dir, "diff", "--binary", "--no-ext-diff",
                             previous_head, new_head).stdout)
                    entry["patch"] = f"patches/{patch_name}"
                    integrated.append(name)
                    previous_head = new_head
            elif disposition == "candidate_for_human_choice":
                exists = _git(clone_dir, "cat-file", "-e", head + "^{commit}", check=False)
                entry["alternatives"] = alternatives.get(name, [])
                if exists.returncode == 0:
                    if gate == "MANUAL_REVIEW_OF_UNRELATED_HISTORY":
                        entry["reason"] = entry["reason"] + \
                            ";no_common_ancestor_baseline_patch"
                    else:
                        base, candidate_patch = _candidate_diff(clone_dir, baseline_head, head)
                        if base is None:
                            entry["reason"] = entry["reason"] + \
                                ";no_common_ancestor_baseline_patch"
                            entry["review_flags"].append("no_common_ancestor")
                        else:
                            patch_name = _claim_patch_name(
                                used_patch_names, f"candidate-{_slug(name)}.patch")
                            (patches / patch_name).write_bytes(candidate_patch)
                            entry["patch"] = f"patches/{patch_name}"
                            entry["files"] = _names(clone_dir, base, head)
                            entry["reason"] = entry["reason"] + \
                                ";standalone_candidate_against_baseline"
                else:
                    entry["reason"] = entry["reason"] + ";head_object_missing_in_clone"
                    entry["review_flags"].append("head_object_missing")
            entries.append(entry)

        final_head = _decode(_git(clone_dir, "rev-parse", "HEAD").stdout).strip()
        final_tree = _decode(_git(clone_dir, "rev-parse", "HEAD^{tree}").stdout).strip()
        clean = not _git(clone_dir, "status", "--porcelain").stdout.strip()
        cumulative = patches / "restoration-integration.patch"
        cumulative.write_bytes(_git(clone_dir, "diff", "--binary", "--no-ext-diff",
                                    baseline_head, final_head).stdout)
        changed_files = _names(clone_dir, baseline_head, final_head)
        validation = None
        validation_ok = True
        if check:
            try:
                run = winhide.run(list(check), cwd=str(clone_dir), capture_output=True,
                                     timeout=timeout, env=_clean_git_env())
                validation = {"command": list(check), "rc": run.returncode,
                              "ok": run.returncode == 0,
                              "stdout_tail": _decode(run.stdout or b"")[-600:],
                              "stderr_tail": _decode(run.stderr or b"")[-600:]}
            except OSError as exc:
                validation = {"command": list(check), "rc": None, "ok": False,
                              "error": f"validation command unavailable: {exc}"}
            except subprocess.TimeoutExpired:
                validation = {"command": list(check), "rc": None, "ok": False,
                              "error": f"validation timed out after {timeout}s"}
            validation_ok = bool(validation.get("ok"))
        summary = {}
        for entry in entries:
            summary[entry["disposition"]] = summary.get(entry["disposition"], 0) + 1
        manifest = {
            "schema": SCHEMA,
            "archaeology": {
                "bundle_stage": stage.name,
                "report_sha256": report_digest,
                "receipt_sha256": receipt_digest,
                "bundle_verified_by_rederivation": True,
                "baseline_branch": report.get("baseline_branch"),
                "baseline_head": baseline_head,
                "branch_count": len(entries),
            },
            "integration": {
                "branch": branch,
                "base": baseline_head,
                "head": final_head,
                "tree": final_tree,
                "clean_working_tree": clean,
                "integrated_branches": integrated,
                "changed_files": changed_files,
                "patch": "patches/restoration-integration.patch",
            },
            "summary": summary,
            "entries": entries,
            "validation": validation,
            "invariants": {
                "source_repository_mutated": False,
                "source_fingerprint_before": before_digest,
                "source_fingerprint_after": None,
                "source_head_before": before_head,
                "source_head_after": None,
                "trial_state": "disposable_clone_removed_after_plan",
                "auto_merge_in_source": False,
                "auto_delete_in_source": False,
                "human_application_required": True,
            },
            "seconds": round(time.time() - started, 2),
        }
        after_digest, after_head = _fingerprint(repo)
        manifest["invariants"]["source_fingerprint_after"] = after_digest
        manifest["invariants"]["source_head_after"] = after_head
        if after_digest != before_digest or after_head != before_head:
            raise RuntimeError("Source repository changed during restoration")
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            output.mkdir(parents=False, exist_ok=False)
        except FileExistsError as exc:
            raise ValueError("output already exists: %s" % output) from exc
        try:
            shutil.copytree(patches, output / "patches")
            (output / "manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                encoding="utf-8", newline="\n")
            (output / "RESTORATION.md").write_text(render_markdown(manifest), encoding="utf-8", newline="\n")
        except BaseException:
            shutil.rmtree(output, ignore_errors=True)
            raise
        return manifest, validation_ok
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def _md_text(value):
    """Keep untrusted text inert in a Markdown report rendered with raw HTML."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\\", "\\\\")
    text = re.sub(r"([`*_\[\]~])", r"\\\1", text)
    return text.replace("|", "\\|")


def _md_code(value):
    """Render a value inside an unambiguous code span, even if it has backticks."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    text = re.sub(r"(\\*)\|", lambda m: m.group(1) + "\\|", text)
    ticks = "`"
    while ticks in text:
        ticks += "`"
    if text.startswith(("`", " ")) or text.endswith(("`", " ")):
        return f"{ticks} {text} {ticks}"
    return f"{ticks}{text}{ticks}"


def render_markdown(manifest):
    a = manifest["archaeology"]
    i = manifest["integration"]
    lines = [
        "# Restoration plan",
        "",
        f"- Evidence bundle: {_md_code(a['bundle_stage'])} (re-verified against the live repository)",
        f"- Report sha256: {_md_code(a['report_sha256'])}",
        f"- Integration branch (disposable clone): {_md_code(i['branch'])} at {_md_code(i['head'])}",
        f"- Cumulative patch: {_md_code(i['patch'])} ({len(i['changed_files'])} files vs baseline)",
        f"- Source repository mutated: no (fingerprint {_md_code(str(manifest['invariants']['source_fingerprint_before'])[:16] + '…')} unchanged)",
        "",
        "| Branch | Gate | Disposition | Reason | Patch |",
        "|---|---|---|---|---|",
    ]
    for e in manifest["entries"]:
        lines.append("| {} | {} | {} | {} | {} |".format(
            _md_code(e["branch"]), _md_text(e["recovery_review_gate"]),
            _md_code(e["disposition"]), _md_text(e["reason"]),
            _md_code(e["patch"]) if e["patch"] else "-"))
    lines += ["", "## Disposition summary", ""]
    for key in sorted(manifest["summary"]):
        lines.append(f"- {_md_code(key)}: {_md_text(manifest['summary'][key])}")
    lines += [
        "",
        "## Invariants",
        "",
        "- Trial merges happened only in a disposable clone that was removed after the plan was written.",
        "- Nothing is merged, moved, reset or deleted in the source repository; applying a patch is an owner review decision.",
        "- Parallel alternatives and content-equivalent duplicates are never collapsed automatically: the report does not prove interchangeability or rename intent.",
        "",
    ]
    v = manifest.get("validation")
    if v:
        command = " ".join(str(x) for x in v.get("command", []))
        lines += ["## Validation", "", f"- Command: {_md_code(command)}",
                  f"- Result: rc={v.get('rc')} ok={v.get('ok')}", ""]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--bundle", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--branch", default="restoration/integrated",
                   help="Integration branch name inside the disposable clone (must start with restoration/)")
    p.add_argument("--timeout", type=float, default=120.0,
                   help="Timeout for the optional validation command (default: 120)")
    p.add_argument("--check", nargs=argparse.REMAINDER, default=None, metavar="ARG",
                   help="Optional validation argv run in the restored clone; must be the last option")
    a = p.parse_args()
    if a.check is not None and len(a.check) == 0:
        print("restoration_architect: --check requires a command", file=sys.stderr)
        raise SystemExit(2)
    try:
        manifest, validation_ok = build_restoration(
            a.repo, a.bundle, a.output, branch=a.branch, check=a.check, timeout=a.timeout)
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"restoration_architect: {exc}", file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps({
        "schema": manifest["schema"],
        "summary": manifest["summary"],
        "integrated_branches": manifest["integration"]["integrated_branches"],
        "changed_files": manifest["integration"]["changed_files"],
        "source_repository_mutated": False,
        "validation": manifest.get("validation"),
    }))
    if not validation_ok:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
