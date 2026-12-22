#!/usr/bin/env python3
"""Generate a qualification report from repository-corpus result records.

Reads one or more raw JSONL corpus result files (as written by
``tools/run_local_corpus.py``), redacts repository paths, classifies failures
and restoration outcomes, and emits deterministic, machine-checkable
qualification artefacts:

  <out-dir>/QUALIFICATION_REPORT.md
  <out-dir>/validation/<label>_records.jsonl  (redacted; input files are never overwritten)
  <out-dir>/validation/qualification_summary.json
  <out-dir>/validation/case_studies.json

The generator never contacts a network and never reads or writes a source
repository. It only reads the result files (and, when still present, the
per-run logs and restoration manifests referenced by those records) to refine
failure classifications and patch counts.

Exit codes: 0 report generated; 2 invalid input; 3 integrity check failed.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import tempfile

SUMMARY_SCHEMA = "repository-archaeologist.qualification-summary.v1"
RECORD_SCHEMA = "repository-archaeologist.qualification-record.v1"
CASES_SCHEMA = "repository-archaeologist.case-studies.v1"

STANDARD_BASELINES = {"main", "master", "trunk", "develop", "development"}
BRANCH_BUCKETS = [
    ("1", 1, 1), ("2-4", 2, 4), ("5-9", 5, 9), ("10-24", 10, 24),
    ("25-49", 25, 49), ("50-99", 50, 99), ("100-199", 100, 199), ("200+", 200, 10**9),
]

FAILURE_DETAILS = {
    "missing_git_object": "git cat-file could not read an object (incomplete or partial object store)",
    "missing_tree_or_object": "git ls-tree could not read a tree (incomplete or partial object store)",
    "repository_root_unavailable": "git could not resolve the repository root (broken path, metadata, or worktree)",
    "worktree_backlink_mismatch": "linked-worktree backlink did not resolve to the repository's own admin directory",
    "analysis_timeout": "analysis step exceeded its configured timeout",
    "analysis_failed": "analysis exited before producing a committed evidence bundle",
}

RESTORATION_DETAILS = {
    "archive_no_patch_required": "restoration produced a manifest with no divergent content requiring a trial patch",
    "restoration_artifacts_unverified": "restoration manifest exists but its patch count could not be established",
    "patch_series_produced": "restoration completed in a disposable clone and retained candidate patches",
    "stage_exited_zero_artifacts_not_retained": "restoration stage exited 0 in an earlier pass; run artifacts were not retained",
    "skipped_below_branch_threshold": "single-branch repository (no non-baseline work to restore)",
    "not_attempted": "analysis did not succeed, so restoration was not attempted",
    "sandbox_clone_failed": "disposable clone failed, usually because a partial clone's promisor remote is unavailable",
    "binary_or_unreadable_blob_diff_failed": "git diff --binary failed on a binary or LFS-style blob",
    "restoration_diff_failed": "restoration diff step failed",
    "restoration_failed": "restoration stage exited non-zero",
    "not_recorded": "no restoration outcome recorded",
}

CASE_ORDER = [
    "multi_branch_restored", "single_branch_noop", "incomplete_git_object_store",
    "worktree_backlink_mismatch", "analysis_timeout", "sandbox_clone_failure",
    "binary_blob_restoration_failure",
]

CASE_NOTES = {
    "multi_branch_restored": "A multi-branch repository where the workflow produced an evidence bundle and a trial restoration patch series inside a disposable clone.",
    "single_branch_noop": "A single-branch repository: evidence is produced and restoration is skipped without touching the source.",
    "incomplete_git_object_store": "An unreadable or incomplete Git object store: the analysis fails closed before claiming a result.",
    "worktree_backlink_mismatch": "A linked worktree whose backlink does not match: the analysis refuses to guess and fails closed.",
    "analysis_timeout": "A repository large enough to hit the configured analysis timeout: recorded as a failed run, not a success.",
    "sandbox_clone_failure": "A partial-clone/object-store edge where the disposable restoration clone cannot fetch missing objects; the source is untouched.",
    "binary_blob_restoration_failure": "Restoration evidence succeeded, but the trial diff failed on a binary/LFS-style blob; reported as a restoration failure, not hidden.",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_tail(path, limit=16000):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            data = fh.read()
    except OSError:
        return ""
    return data[-limit:]


def _json_or_none(text):
    if not isinstance(text, str) or not text.strip().startswith("{"):
        return None
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def classify_analysis_failure(raw):
    """Return (class, detail) for a failed analysis record, without exposing paths."""
    if raw.get("failure_class"):
        cls = str(raw["failure_class"])
        return cls, FAILURE_DETAILS.get(cls, FAILURE_DETAILS["analysis_failed"])
    envelope = _json_or_none(raw.get("error"))
    run_dir = raw.get("run_dir")
    workflow = None
    if isinstance(run_dir, str) and run_dir:
        wf_path = os.path.join(run_dir, "out", "workflow.json")
        if os.path.isfile(wf_path):
            try:
                with open(wf_path, "r", encoding="utf-8", errors="replace") as fh:
                    workflow = json.load(fh)
            except (OSError, ValueError):
                workflow = None
    timed_out = bool(raw.get("timed_out"))
    for env in (envelope, workflow):
        if isinstance(env, dict) and (env.get("timed_out") or any(
                isinstance(st, dict) and st.get("timed_out") for st in env.get("steps", []) or [])):
            timed_out = True
    if timed_out:
        return "analysis_timeout", FAILURE_DETAILS["analysis_timeout"]
    log = ""
    if isinstance(run_dir, str) and run_dir:
        log = _read_tail(os.path.join(run_dir, "out", "analysis.log"))
    text = log + "\n" + (raw.get("error") or "")
    patterns = [
        (r"Linked worktree backlink mismatch", "worktree_backlink_mismatch"),
        (r"cat-file", "missing_git_object"),
        (r"ls-tree", "missing_tree_or_object"),
        (r"--show-toplevel|not a git repository", "repository_root_unavailable"),
        (r"timed out|timeout after", "analysis_timeout"),
    ]
    for pattern, cls in patterns:
        if re.search(pattern, text, re.I | re.S):
            return cls, FAILURE_DETAILS[cls]
    return "analysis_failed", FAILURE_DETAILS["analysis_failed"]


def classify_restoration(raw, manifest_info):
    """Return (status, class, detail) for the restoration stage."""
    recorded_status = raw.get("restoration_status")
    recorded_class = raw.get("restoration_class")
    if (isinstance(recorded_status, str) and isinstance(recorded_class, str)
            and recorded_class in RESTORATION_DETAILS):
        return recorded_status, recorded_class, RESTORATION_DETAILS[recorded_class]
    if raw.get("success") is False:
        return "not_attempted", "not_attempted", RESTORATION_DETAILS["not_attempted"]
    if raw.get("restore_skipped"):
        return "skipped", "skipped_below_branch_threshold", RESTORATION_DETAILS["skipped_below_branch_threshold"]
    if raw.get("restore_ok") is True:
        if manifest_info.get("manifest_present"):
            count = manifest_info.get("patch_count")
            if count == 0:
                return "succeeded", "archive_no_patch_required", RESTORATION_DETAILS["archive_no_patch_required"]
            if isinstance(count, int) and count > 0:
                return "succeeded", "patch_series_produced", RESTORATION_DETAILS["patch_series_produced"]
            return "unknown", "restoration_artifacts_unverified", RESTORATION_DETAILS["restoration_artifacts_unverified"]
        return "succeeded", "stage_exited_zero_artifacts_not_retained", RESTORATION_DETAILS["stage_exited_zero_artifacts_not_retained"]
    if raw.get("restore_ok") is False:
        err = raw.get("restore_error") or ""
        if "sandbox clone failed" in err:
            cls = "sandbox_clone_failed"
        elif "git diff --binary" in err or "unsupported filetype" in err:
            cls = "binary_or_unreadable_blob_diff_failed"
        elif "git diff" in err or "diff" in err.lower():
            cls = "restoration_diff_failed"
        else:
            cls = "restoration_failed"
        return "failed", cls, RESTORATION_DETAILS[cls]
    return "not_recorded", "not_recorded", RESTORATION_DETAILS["not_recorded"]


def _manifest_patch_refs(manifest):
    """Return the manifest's patch refs, or None when the manifest is malformed."""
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


def _manifest_patch_count(restore_dir):
    """Return (manifest_present, patch_count) from a retained restoration dir.

    A manifest that cannot be parsed, is not an object, or whose patch list does
    not match the retained .patch files is intentionally inconclusive: callers
    must report that as unverified rather than silently treating zero patches
    as "nothing needed restoring".
    """
    manifest_path = os.path.join(restore_dir, "manifest.json")
    if not os.path.isfile(manifest_path):
        return False, None
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.loads(fh.read())
    except (OSError, ValueError):
        return True, None
    if not isinstance(manifest, dict):
        return True, None
    refs = _manifest_patch_refs(manifest)
    if refs is None:
        return True, None
    patches_dir = os.path.join(restore_dir, "patches")
    on_disk = (len([n for n in os.listdir(patches_dir) if n.endswith(".patch")])
               if os.path.isdir(patches_dir) else 0)
    if refs:
        if len(refs) != on_disk:
            return True, None
        return True, len(refs)
    if "patches" in manifest or "trial_patches" in manifest:
        return True, 0
    # Legacy manifests with no patch metadata: retain the old file-count fallback.
    return True, on_disk


def _inspect_restoration_artifacts(raw):
    """Read-only inspection of retained restoration artifacts, when available."""
    if "restoration_manifest_present" in raw:
        patch_count = raw.get("restoration_patch_count")
        return {"manifest_present": bool(raw.get("restoration_manifest_present")),
                "patch_count": patch_count if isinstance(patch_count, int) else None}
    run_dir = raw.get("run_dir")
    info = {"manifest_present": False, "patch_count": None}
    if not isinstance(run_dir, str) or not run_dir:
        return info
    restore_dir = os.path.join(run_dir, "restore")
    present, patch_count = _manifest_patch_count(restore_dir)
    info["manifest_present"] = present
    info["patch_count"] = patch_count
    return info


def normalize_record(label, raw):
    sig = str(raw.get("sig") or "")
    rid = "%s:%s" % (label, sig[:12] if sig else "unknown")
    baseline = raw.get("baseline")
    baseline_class = baseline if baseline in STANDARD_BASELINES else ("custom" if baseline else None)
    manifest_info = _inspect_restoration_artifacts(raw)
    status, rest_class, rest_detail = classify_restoration(raw, manifest_info)
    ok = bool(raw.get("success"))
    failure_class = None
    failure_detail = None
    if not ok:
        failure_class, failure_detail = classify_analysis_failure(raw)
    started = str(raw.get("started") or "")
    return {
        "schema": RECORD_SCHEMA,
        "id": rid,
        "corpus": label,
        "ref_signature": sig,
        "branches": int(raw.get("branches") or 0),
        "baseline_class": baseline_class,
        "date": started[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", started) else None,
        "analysis": {
            "succeeded": ok,
            "workflow_seconds": raw.get("workflow_seconds"),
            "exhibit_bytes": raw.get("exhibit_bytes") if ok else None,
            "failure_class": failure_class,
            "failure_detail": failure_detail,
        },
        "restoration": {
            "status": status,
            "class": rest_class,
            "detail": rest_detail,
            "seconds": raw.get("restore_seconds"),
            "manifest_present": bool(manifest_info["manifest_present"]),
            "patch_count": manifest_info["patch_count"],
        },
        "integrity": {
            "source_mutated": bool(raw.get("mutated")),
            "fingerprint_unverified": bool(raw.get("fingerprint_unverified")),
            "ref_state_digest": raw.get("fingerprint"),
        },
    }


def _bucket(branches):
    for name, lo, hi in BRANCH_BUCKETS:
        if lo <= branches <= hi:
            return name
    return "200+"


def _rate(n, d):
    return round(n / d, 4) if d else None


def build_summary(inputs, records):
    by_corpus = collections.OrderedDict()
    for label, _path, sha, _rows in inputs:
        by_corpus[label] = {
            "input_sha256": sha, "repositories": 0, "analysis_succeeded": 0,
            "analysis_failed": 0, "branches_analyzed": 0, "multi_branch_repositories": 0,
            "exhibit_bytes": 0, "patch_series_produced": 0, "candidate_patches": 0,
            "restoration_failed_closed": 0, "source_mutations": 0, "fingerprint_unverified": 0,
        }
    failure_counts = collections.Counter()
    restoration_counts = collections.Counter()
    bucket_counts = collections.Counter()
    patch_total = 0
    for rec in records:
        c = by_corpus[rec["corpus"]]
        c["repositories"] += 1
        c["fingerprint_unverified"] += int(rec["integrity"]["fingerprint_unverified"])
        c["source_mutations"] += int(rec["integrity"]["source_mutated"])
        if rec["analysis"]["succeeded"]:
            c["analysis_succeeded"] += 1
            c["branches_analyzed"] += rec["branches"]
            c["exhibit_bytes"] += int(rec["analysis"]["exhibit_bytes"] or 0)
            if rec["branches"] > 1:
                c["multi_branch_repositories"] += 1
            bucket_counts[_bucket(rec["branches"])] += 1
        else:
            c["analysis_failed"] += 1
            failure_counts[rec["analysis"]["failure_class"] or "analysis_failed"] += 1
        rest = rec["restoration"]
        restoration_counts[rest["class"]] += 1
        if rest["class"] == "patch_series_produced":
            c["patch_series_produced"] += 1
            n = int(rest["patch_count"] or 0)
            c["candidate_patches"] += n
            patch_total += n
        elif rest["status"] == "failed":
            c["restoration_failed_closed"] += 1

    total_repos = len(records)
    total_ok = sum(c["analysis_succeeded"] for c in by_corpus.values())
    total_failed = sum(c["analysis_failed"] for c in by_corpus.values())
    total_multi = sum(c["multi_branch_repositories"] for c in by_corpus.values())
    total_mutations = sum(c["source_mutations"] for c in by_corpus.values())
    cases = select_case_studies(records)
    checks = [
        {"name": "analysis_success_implies_exhibit_bytes",
         "passed": all((r["analysis"]["exhibit_bytes"] or 0) > 0 for r in records if r["analysis"]["succeeded"]),
         "detail": "every successful analysis record reports a non-empty offline exhibit"},
        {"name": "no_source_repository_mutated", "passed": total_mutations == 0,
         "detail": "source repository fingerprints matched before and after each run"},
        {"name": "unique_record_ids", "passed": len({r["id"] for r in records}) == len(records),
         "detail": "each record maps to one anonymised repository id"},
        {"name": "patch_series_has_patch_files",
         "passed": all((r["restoration"]["patch_count"] or 0) > 0 for r in records if r["restoration"]["class"] == "patch_series_produced"),
         "detail": "each retained restoration patch series contains at least one .patch file"},
    ]
    summary = {
        "schema": SUMMARY_SCHEMA,
        "scope": "host-agnostic repository qualification over local and cloned Git repositories",
        "redaction": "repository paths, run directories and raw error text are omitted from all generated artefacts",
        "inputs": [{"label": label, "rows": len([r for r in records if r["corpus"] == label]),
                    "input_sha256": sha, "filename": os.path.basename(path)}
                   for label, path, sha, _rows in inputs],
        "totals": {
            "repositories": total_repos, "analyses_succeeded": total_ok,
            "analyses_failed_closed": total_failed, "analysis_success_rate": _rate(total_ok, total_repos),
            "branches_analyzed": sum(c["branches_analyzed"] for c in by_corpus.values()),
            "multi_branch_repositories": total_multi, "single_branch_repositories": total_ok - total_multi,
            "evidence_bundles": total_ok, "exhibit_bytes": sum(c["exhibit_bytes"] for c in by_corpus.values()),
            "restoration_patch_series": sum(c["patch_series_produced"] for c in by_corpus.values()),
            "candidate_patches": patch_total,
            "restoration_failed_closed": sum(c["restoration_failed_closed"] for c in by_corpus.values()),
            "restoration_skipped": restoration_counts["skipped_below_branch_threshold"],
            "source_mutations": total_mutations,
            "fingerprint_unverified": sum(c["fingerprint_unverified"] for c in by_corpus.values()),
        },
        "by_corpus": by_corpus,
        "branch_buckets_successful_analyses": [{"bucket": n, "repositories": bucket_counts[n]} for n, _lo, _hi in BRANCH_BUCKETS],
        "failure_taxonomy": [{"class": cls, "count": n, "detail": FAILURE_DETAILS.get(cls, FAILURE_DETAILS["analysis_failed"])}
                             for cls, n in sorted(failure_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        "restoration_taxonomy": [{"class": cls, "count": n, "detail": RESTORATION_DETAILS.get(cls, "")}
                                 for cls, n in sorted(restoration_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        "integrity_checks": checks,
        "case_studies_file": "case_studies.json",
        "case_study_count": len(cases),
    }
    return summary


def _public_case(rec, category):
    return {
        "case_category": category, "why_included": CASE_NOTES[category],
        "corpus": rec["corpus"],
        "repository": {"id": rec["id"], "ref_signature": rec["ref_signature"], "branches": rec["branches"],
                       "baseline_class": rec["baseline_class"], "date": rec["date"]},
        "analysis": rec["analysis"], "restoration": rec["restoration"], "integrity": rec["integrity"],
    }


def select_case_studies(records):
    """Pick one deterministic example per edge/success category."""
    picked = []
    used = set()

    def take(category, candidates):
        pool = sorted([r for r in candidates if r["id"] not in used],
                      key=lambda r: (-r["branches"], r["corpus"], r["ref_signature"]))
        if not pool:
            return
        rec = pool[0]
        used.add(rec["id"])
        picked.append(_public_case(rec, category))

    ok = [r for r in records if r["analysis"]["succeeded"]]
    restored = [r for r in ok if r["restoration"]["class"] == "patch_series_produced"]
    for label in sorted({r["corpus"] for r in restored})[:2]:
        take("multi_branch_restored", [r for r in restored if r["corpus"] == label])
    take("single_branch_noop", [r for r in ok if r["branches"] == 1 and r["restoration"]["status"] == "skipped"])
    take("incomplete_git_object_store", [r for r in records if not r["analysis"]["succeeded"]
                                          and r["analysis"]["failure_class"] in ("missing_git_object", "missing_tree_or_object")])
    take("worktree_backlink_mismatch", [r for r in records if r["analysis"]["failure_class"] == "worktree_backlink_mismatch"])
    take("analysis_timeout", [r for r in records if r["analysis"]["failure_class"] == "analysis_timeout"])
    take("sandbox_clone_failure", [r for r in records if r["restoration"]["class"] == "sandbox_clone_failed"])
    take("binary_blob_restoration_failure", [r for r in records if r["restoration"]["class"] == "binary_or_unreadable_blob_diff_failed"])
    order = {name: i for i, name in enumerate(CASE_ORDER)}
    picked.sort(key=lambda c: (order.get(c["case_category"], 99), c["corpus"], c["repository"]["ref_signature"]))
    cases = []
    for i, case in enumerate(picked, 1):
        entry = {"case_id": "CS-%02d" % i}
        entry.update(case)
        cases.append(entry)
    return cases


def _fmt_bytes(v):
    if v is None:
        return "—"
    n = int(v)
    return ("%.2f MB" % (n / (1024.0 * 1024.0))) if n >= 1024 * 1024 else ("%.1f KB" % (n / 1024.0))


def render_markdown(summary, cases):
    t = summary["totals"]
    lines = []
    a = lines.append
    a("# Qualification report: repository archaeology on real Git repositories")
    a("")
    a("<!-- Generated by tools/qualification_report.py. Do not edit by hand; edit the records and regenerate. -->")
    a("")
    a("This report is generated from per-repository result records produced by the host-agnostic corpus runner")
    a("(`tools/run_local_corpus.py`). Repository paths, run directories and raw error text are redacted;")
    a("the redacted per-repository records are checked in beside this report under `validation/`.")
    a("The run covers laptop Git repositories found on the local filesystem and a set of ordinary Git clones;")
    a("no step depends on the GitHub API, `gh`, or any remote metadata.")
    a("")
    a("## Headline")
    a("")
    a("| Measure | Value |")
    a("|---|---:|")
    rows = [
        ("Repositories probed", "{:,}".format(t["repositories"])),
        ("Analyses succeeded (committed evidence + offline exhibit)", "{:,}".format(t["analyses_succeeded"])),
        ("Analyses failed closed", "{:,}".format(t["analyses_failed_closed"])),
        ("Branches analysed", "{:,}".format(t["branches_analyzed"])),
        ("Multi-branch repositories", "{:,}".format(t["multi_branch_repositories"])),
        ("Single-branch repositories", "{:,}".format(t["single_branch_repositories"])),
        ("Offline exhibit bytes emitted", _fmt_bytes(t["exhibit_bytes"])),
        ("Restoration patch series produced", "{:,}".format(t["restoration_patch_series"])),
        ("Candidate patches produced in disposable clones", "{:,}".format(t["candidate_patches"])),
        ("Restoration stages failed closed", "{:,}".format(t["restoration_failed_closed"])),
        ("Restoration stages skipped (single-branch)", "{:,}".format(t["restoration_skipped"])),
        ("Source repositories mutated", "{:,}".format(t["source_mutations"])),
        ("Fingerprints unverified (a timed-out fingerprint part)", "{:,}".format(t["fingerprint_unverified"])),
    ]
    for k, v in rows:
        a("| {} | {} |".format(k, v))
    a("")
    a("## Provenance")
    a("")
    a("| Corpus | Repositories | Input file | Input SHA-256 |")
    a("|---|---:|---|---|")
    for label, c in summary["by_corpus"].items():
        inp = next(i for i in summary["inputs"] if i["label"] == label)
        a("| `{}` | {:,} | `{}` | `{}` |".format(label, c["repositories"], inp["filename"], inp["input_sha256"]))
    a("")
    a("| Corpus | OK | Failed | Branches | Multi-branch | Patch series | Patches | Rest. failed | Mutated |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, c in summary["by_corpus"].items():
        a("| `{}` | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            label, c["analysis_succeeded"], c["analysis_failed"], c["branches_analyzed"],
            c["multi_branch_repositories"], c["patch_series_produced"], c["candidate_patches"],
            c["restoration_failed_closed"], c["source_mutations"]))
    a("")
    a("## Repository size distribution (successful analyses)")
    a("")
    a("| Branches in repository | Repositories |")
    a("|---|---:|")
    for row in summary["branch_buckets_successful_analyses"]:
        a("| {} | {:,} |".format(row["bucket"], row["repositories"]))
    a("")
    a("## Failure taxonomy")
    a("")
    a("Failed runs are kept in the denominator and never counted as successes.")
    a("")
    a("| Failure class | Count | Meaning |")
    a("|---|---:|---|")
    for row in summary["failure_taxonomy"]:
        a("| `{}` | {} | {} |".format(row["class"], row["count"], row["detail"]))
    if not summary["failure_taxonomy"]:
        a("| — | 0 | no analysis failures in this corpus |")
    a("")
    a("## Restoration taxonomy")
    a("")
    a("Trial restoration runs only in a disposable clone; the source is fingerprinted before and after.")
    a("")
    a("| Restoration class | Count | Meaning |")
    a("|---|---:|---|")
    for row in summary["restoration_taxonomy"]:
        a("| `{}` | {} | {} |".format(row["class"], row["count"], row["detail"]))
    a("")
    a("## Integrity checks")
    a("")
    a("| Check | Result | Detail |")
    a("|---|---|---|")
    for check in summary["integrity_checks"]:
        a("| `{}` | {} | {} |".format(check["name"], "PASS" if check["passed"] else "FAIL", check["detail"]))
    a("")
    a("Checks failing here make the report command exit with status 3 so CI fails closed.")
    a("")
    a("## Case studies")
    a("")
    a("Selected mechanically from the result records: the success path and the honest failure edges.")
    a("")
    if cases:
        a("| Case | Category | Corpus | Branches | Analysis | Restoration | Patches | Source mutated |")
        a("|---|---|---|---:|---|---|---:|---|")
        for c in cases:
            analysis = "ok" if c["analysis"]["succeeded"] else ("FAIL: `%s`" % c["analysis"]["failure_class"])
            rest_txt = "`%s`" % c["restoration"]["class"]
            if c["restoration"]["status"] == "failed":
                rest_txt = "FAIL: `%s`" % c["restoration"]["class"]
            a("| {} | `{}` | `{}` | {} | {} | {} | {} | {} |".format(
                c["case_id"], c["case_category"], c["corpus"], c["repository"]["branches"], analysis, rest_txt,
                c["restoration"]["patch_count"] if c["restoration"]["patch_count"] is not None else "—",
                "yes" if c["integrity"]["source_mutated"] else "no"))
        a("")
        for c in cases:
            a("### {} — {}".format(c["case_id"], c["case_category"]))
            a("")
            a(c["why_included"])
            a("")
            a("- Repository: `{}` ({} branch{}, baseline: {}, date: {})".format(
                c["repository"]["id"], c["repository"]["branches"],
                "" if c["repository"]["branches"] == 1 else "es",
                c["repository"]["baseline_class"] or "unknown", c["repository"]["date"] or "unknown"))
            a("- Analysis: {} ({} s workflow, exhibit {})".format(
                "succeeded" if c["analysis"]["succeeded"] else "failed closed",
                c["analysis"]["workflow_seconds"] if c["analysis"]["workflow_seconds"] is not None else "—",
                _fmt_bytes(c["analysis"]["exhibit_bytes"])))
            if c["analysis"]["failure_class"]:
                a("- Failure: `{}` — {}".format(c["analysis"]["failure_class"], c["analysis"]["failure_detail"]))
            a("- Restoration: `{}` ({}; {} s)".format(
                c["restoration"]["class"], c["restoration"]["detail"],
                c["restoration"]["seconds"] if c["restoration"]["seconds"] is not None else "—"))
            a("- Source mutated: {}; fingerprint unverified: {}".format(
                "yes" if c["integrity"]["source_mutated"] else "no",
                "yes" if c["integrity"]["fingerprint_unverified"] else "no"))
            a("")
    else:
        a("No case study matched the selection rules in this corpus.")
        a("")
    a("## Reproduce")
    a("")
    a("```sh")
    a("python tools/qualification_report.py \\")
    a("  --corpus local=path/to/local_results.jsonl \\")
    a("  --corpus github_clone=path/to/github_clone_results.jsonl \\")
    a("  --out-dir docs")
    a("```")
    a("")
    a("The command only reads the supplied result records (and any retained run logs they reference),")
    a("writes redacted records plus JSON and Markdown summaries, and exits non-zero if an integrity check fails.")
    a("")
    return "\n".join(lines).rstrip() + "\n"


def parse_corpus(spec):
    if "=" not in spec:
        raise ValueError("--corpus must be LABEL=PATH (got %r)" % spec)
    label, path = spec.split("=", 1)
    if not re.match(r"^[A-Za-z0-9_.-]+$", label):
        raise ValueError("invalid corpus label %r" % label)
    if not os.path.isfile(path):
        raise ValueError("corpus file does not exist: %s" % path)
    return label, path


def load_corpus(label, path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise ValueError("%s:%d: invalid JSON (%s)" % (path, lineno, exc))
            if not isinstance(obj, dict):
                raise ValueError("%s:%d: record must be a JSON object" % (path, lineno))
            rows.append(obj)
    if not rows:
        raise ValueError("%s: no records" % path)
    return rows


def _atomic_write(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def generate(corpus_specs, out_dir):
    inputs = []
    records = []
    used_ids = set()
    seen = set()
    for spec in corpus_specs:
        label, path = parse_corpus(spec)
        if label in seen:
            raise ValueError("duplicate corpus label %r" % label)
        seen.add(label)
        rows = load_corpus(label, path)
        inputs.append((label, path, sha256_file(path), rows))
        for raw in rows:
            rec = normalize_record(label, raw)
            base_id = rec["id"]
            suffix = 2
            while rec["id"] in used_ids:
                rec["id"] = "%s#%d" % (base_id, suffix)
                suffix += 1
            used_ids.add(rec["id"])
            records.append(rec)
    summary = build_summary(inputs, records)
    cases = select_case_studies(records)
    validation_dir = os.path.join(out_dir, "validation")
    os.makedirs(validation_dir, exist_ok=True)
    for label, path, _sha, _rows in inputs:
        out_path = os.path.join(validation_dir, label + "_records.jsonl")
        if os.path.realpath(path) == os.path.realpath(out_path):
            raise ValueError("output would overwrite input corpus: %s" % path)
        payload = "".join(
            json.dumps(rec, sort_keys=True) + "\n"
            for rec in (r for r in records if r["corpus"] == label)
        ).encode("utf-8")
        _atomic_write(out_path, payload)
    _atomic_write(os.path.join(validation_dir, "qualification_summary.json"),
                  (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    cases_doc = {
        "schema": CASES_SCHEMA,
        "selection": "deterministic: largest restored repository per corpus plus one example of each honest edge",
        "selected": len(cases),
        "cases": cases,
    }
    _atomic_write(os.path.join(validation_dir, "case_studies.json"),
                  (json.dumps(cases_doc, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    report_path = os.path.join(out_dir, "QUALIFICATION_REPORT.md")
    _atomic_write(report_path, render_markdown(summary, cases).encode("utf-8"))
    return summary, cases, report_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate a qualification report from corpus result records.")
    ap.add_argument("--corpus", action="append", required=True, metavar="LABEL=PATH",
                    help="result JSONL to include (may be repeated)")
    ap.add_argument("--out-dir", required=True, help="directory to write QUALIFICATION_REPORT.md and validation/")
    args = ap.parse_args(argv)
    try:
        summary, cases, report_path = generate(args.corpus, args.out_dir)
    except ValueError as exc:
        print("qualification_report: %s" % exc, file=sys.stderr)
        return 2
    failed = [c["name"] for c in summary["integrity_checks"] if not c["passed"]]
    print("qualification_report: %d repositories, %d succeeded, %d failed; %d case studies"
          % (summary["totals"]["repositories"], summary["totals"]["analyses_succeeded"],
             summary["totals"]["analyses_failed_closed"], len(cases)))
    print("qualification_report: wrote %s" % report_path)
    if failed:
        print("qualification_report: integrity check(s) failed: %s" % ", ".join(failed), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
