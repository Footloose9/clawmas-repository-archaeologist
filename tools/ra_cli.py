"""Repository Archaeologist unified command line entry point (stdlib only)."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import winhide
import cross_branch_synthesis
import patch_series
import ci_gate
import repo_scope
import sys

__version__ = "1.0.0"
SCHEMA_DOSSIER = "repository-archaeologist.dossier.v1"
SCHEMA_PORTFOLIO = "repository-archaeologist.portfolio.v1"
TOOLS = Path(__file__).resolve().parent


class CliError(Exception):
    """A controlled, user-facing failure."""


def _sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _run(script, args, *, timeout=None, echo=False):
    cmd = [sys.executable, str(TOOLS / script), *map(str, args)]
    try:
        proc = winhide.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise CliError("step timed out after %ss: %s" % (timeout, script)) from exc
    except OSError as exc:
        raise CliError("cannot launch %s: %s" % (script, exc)) from exc
    if echo:
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.stderr:
            sys.stderr.write(proc.stderr)
    return proc


def _json_from(proc, script):
    text = (proc.stdout or "").strip().splitlines()
    for line in reversed(text):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    raise CliError("%s produced no JSON summary (exit %s): %s" % (
        script, proc.returncode, ((proc.stderr or proc.stdout or "").strip()[-500:])))


def _source_separate(source, target):
    try:
        source = repo_scope.repository_root(source)
    except ValueError as exc:
        raise CliError(str(exc)) from exc
    target = Path(target).resolve()
    if target == source or source in target.parents or target in source.parents:
        raise CliError("output must be separate from the source repository")
    return source, target


def _git(repo, *args):
    git = shutil.which("git")
    native = Path(r"C:\Program Files\Git\cmd\git.exe")
    if sys.platform == "win32" and native.is_file():
        git = str(native)
    if not git:
        raise CliError("git executable not found")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"})
    proc = winhide.run([git, "-c", "safe.directory=*", "-c", "core.autocrlf=false",
                        "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                        "-C", str(repo), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=90, env=env)
    if proc.returncode:
        raise CliError("git %s failed: %s" % (" ".join(args), proc.stderr.strip()[:300]))
    return proc.stdout


def _symbolic_head(repo):
    try:
        return _git(repo, "symbolic-ref", "-q", "HEAD").strip()
    except CliError:
        return ""


def _fingerprint(repo):
    return {
        "head": _git(repo, "rev-parse", "--verify", "HEAD").strip(),
        # A detached HEAD is a valid state to analyse, so an absent symbolic ref is recorded as "".
        "symbolic_head": _symbolic_head(repo),
        "refs": _git(repo, "show-ref").strip(),
    }


def _validate_out(out):
    out = Path(out).resolve()
    if out.exists():
        raise CliError("output already exists; refusing to overwrite: %s" % out)
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


def _bundle_exists(base):
    """Accept a published evidence base (marker lives beside it as BASE.commit)."""
    if base.is_dir() and (base / "commit.json").is_file():
        return True
    marker = base.with_name(base.name + ".commit")
    return marker.is_file() and not marker.is_symlink()


def _tree_digests(root, exclude=()):
    files = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_file() and not path.is_symlink():
            rel = path.relative_to(root).as_posix()
            if rel in exclude:
                continue
            files[rel] = {"sha256": _sha256(path), "bytes": path.stat().st_size}
    return files


def _baseline(repo, requested):
    try:
        return repo_scope.resolve_baseline(repo, requested)
    except (ValueError, OSError) as exc:
        raise CliError(str(exc)) from exc


def cmd_analyze(a):
    repo, out = _source_separate(a.repo, a.out)
    baseline = _baseline(repo, a.baseline)
    if out.exists():
        raise CliError("output already exists; refusing to overwrite: %s" % out)
    before = _fingerprint(repo)
    proc = _run("run_workflow.py", ["--repo", repo, "--output", out,
                                    "--baseline", baseline, "--timeout", a.timeout])
    after = _fingerprint(repo)
    if before != after:
        raise CliError("source repository changed during analysis; refusing to claim success")
    summary = _json_from(proc, "run_workflow.py")
    print(json.dumps({"schema": "repository-archaeologist.analyze.v1",
                      "success": bool(summary.get("success")),
                      "source_mutated": False,
                      "evidence_marker": str(out / "evidence.commit"),
                      "evidence_bundle_base": str(out / "evidence"),
                      "exhibit": str(out / "exhibit.html"),
                      "workflow": str(out / "workflow.json"),
                      "steps": summary.get("steps")}, indent=2))
    return 0 if summary.get("success") and proc.returncode == 0 else 3


def cmd_restore(a):
    repo, out = _source_separate(a.repo, a.output)
    bundle = Path(a.bundle).resolve()
    if not _bundle_exists(bundle):
        raise CliError("committed evidence marker not found: %s" % bundle.with_name(bundle.name + ".commit"))
    args = ["--repo", repo, "--bundle", bundle, "--output", out,
            "--branch", a.branch, "--timeout", a.timeout]
    if a.check:
        args += ["--check", *a.check]
    proc = _run("restoration_architect.py", args, echo=True)
    if proc.returncode not in (0, 3):
        return proc.returncode or 2
    return proc.returncode


def cmd_verify(a):
    repo, bundle = _source_separate(a.repo, a.bundle)
    if not _bundle_exists(bundle):
        raise CliError("committed evidence marker not found: %s" % bundle.with_name(bundle.name + ".commit"))
    argv = ["--repo", repo, "--bundle", bundle, "--verify"]
    if a.baseline is not None:
        argv += ["--baseline", a.baseline]
    proc = _run("recoverable_run.py", argv)
    ok = proc.returncode == 0
    print(json.dumps({"schema": "repository-archaeologist.verify.v1",
                      "verified": ok, "bundle": str(bundle),
                      "detail": ((proc.stdout or "") + (proc.stderr or "")).strip()[-800:]},
                     indent=2))
    return 0 if ok else 2


def _disposition(workflow_ok, plan_summary):
    if not workflow_ok:
        return "failed_closed"
    for key in ("requires_human_merge_resolution", "candidate_for_human_choice",
                "restoration_candidate", "conflict"):
        if int(plan_summary.get(key, 0) or 0) > 0:
            return "needs_review"
    return "success"


def cmd_dossier(a):
    repo, out = _source_separate(a.repo, a.out)
    baseline = _baseline(repo, a.baseline)
    if out.exists():
        raise CliError("output already exists; refusing to overwrite: %s" % out)
    before = _fingerprint(repo)
    out.mkdir(parents=True, exist_ok=False)
    analysis = out / "analysis"
    proc = _run("run_workflow.py", ["--repo", repo, "--output", analysis,
                                    "--baseline", baseline, "--timeout", a.timeout])
    workflow = _json_from(proc, "run_workflow.py")
    if not workflow.get("success") or proc.returncode != 0:
        raise CliError("analysis failed closed; partial evidence kept at %s" % analysis)
    bundle = analysis / "evidence"
    verify = _run("recoverable_run.py", ["--repo", repo, "--bundle", bundle,
                                         "--baseline", baseline, "--verify"])
    (out / "verification.log").write_text(
        (verify.stdout or "") + (verify.stderr or ""), encoding="utf-8", newline="\n")
    if verify.returncode != 0:
        raise CliError("re-verification failed; refusing to publish a dossier")
    restoration = out / "restoration"
    rest = _run("restoration_architect.py",
                ["--repo", repo, "--bundle", bundle, "--output", restoration,
                 "--timeout", a.timeout])
    if rest.returncode not in (0, 3):
        raise CliError("restoration stage failed closed (exit %s): %s" % (
            rest.returncode, (rest.stderr or rest.stdout or "").strip()[-400:]))
    rest_info = _json_from(rest, "restoration_architect.py")
    plan_summary = rest_info.get("summary") or {}
    manifest_path = restoration / "manifest.json"
    if not manifest_path.is_file():
        raise CliError("restoration plan was not retained")
    plan = json.loads(manifest_path.read_text(encoding="utf-8"))
    plan_summary = plan.get("summary") or plan_summary
    shutil.copyfile(analysis / "exhibit.html", out / "exhibit.html")
    if getattr(a, "historical_dependencies", False):
        history = _run("history_reconstruction_trial.py", ["investigate", repo, out / "historical-dependencies.json"])
        if history.returncode != 0:
            raise CliError("historical dependency investigation failed; partial dossier retained")
    temporal_source = getattr(a, "temporal_source", None)
    if temporal_source:
        from temporal_lineage import investigate
        source = Path(temporal_source).resolve()
        revision = "3b7a88a437113acc33450e05287d8fafa3ad50cf"
        if _git(source, "rev-parse", "HEAD").strip() != revision:
            raise CliError("unexpected temporal reasoning revision")
        sys.path.insert(0, str(source))
        try:
            from examples.typed_temporal import analyze
            result = investigate(repo, analyze)
        finally:
            sys.path.pop(0)
        result["reasoning_revision"] = revision
        (out / "temporal-lineage.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    after = _fingerprint(repo)
    if before != after:
        raise CliError("source repository changed during dossier build")
    patches = []
    for patch in sorted((restoration / "patches").glob("*.patch")):
        patches.append({"path": patch.relative_to(out).as_posix(),
                        "sha256": _sha256(patch), "bytes": patch.stat().st_size})
    disposition = _disposition(True, plan_summary)
    exhibit = out / "exhibit.html"
    manifest = {
        "schema": SCHEMA_DOSSIER,
        "tool": "repository-archaeologist",
        "disposition": disposition,
        "repository": {"root": str(repo), "baseline": baseline},
        "analysis": {
            "success": True,
            "workflow_sha256": _sha256(analysis / "workflow.json"),
            "evidence_commit_sha256": _sha256(analysis / "evidence.commit"),
            "exhibit_sha256": _sha256(exhibit),
            "exhibit_bytes": exhibit.stat().st_size,
        },
        "verification": {
            "re_derived_from_live_repository": True,
            "log_sha256": _sha256(out / "verification.log"),
            "log": "verification.log",
        },
        "restoration": {
            "summary": plan_summary,
            "manifest_sha256": _sha256(manifest_path),
            "manifest": "restoration/manifest.json",
            "patches": patches,
            "auto_merge": False,
            "auto_delete": False,
        },
        "invariants": {
            "source_repository_mutated": False,
            "fingerprint_before": before,
            "fingerprint_after": after,
            "recommendation_only": True,
        },
        "files": _tree_digests(out, exclude=("manifest.json",)),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8", newline="\n")
    print(json.dumps({"schema": SCHEMA_DOSSIER, "dossier": str(out),
                      "disposition": disposition,
                      "patches": len(patches),
                      "restoration_summary": plan_summary,
                      "source_mutated": False}, indent=2))
    return 0


PORTFOLIO_FAILURE = {"binary_or_unreadable_blob_diff_failed", "sandbox_clone_failed",
                     "not_attempted", "restoration_diff_failed", "restoration_failed"}
PORTFOLIO_REVIEW = {"patch_series_produced", "stage_exited_zero_artifacts_not_retained",
                    "restoration_artifacts_unverified"}
PORTFOLIO_ARCHIVED = {"archive_no_patch_required", "skipped_below_branch_threshold"}


def _classify_portfolio(record):
    analysis = record.get("analysis") or {}
    if not analysis.get("succeeded"):
        return "failed_closed"
    rest = record.get("restoration") or {}
    klass = rest.get("class")
    status = rest.get("status")
    if status == "failed" or klass in PORTFOLIO_FAILURE:
        return "failed_closed"
    if klass in PORTFOLIO_REVIEW:
        return "needs_review"
    if klass in PORTFOLIO_ARCHIVED and status in ("succeeded", "skipped"):
        return "success"
    # Unknown or unrecorded restoration state must never be reported as success.
    return "needs_review"


def cmd_skill_path(a):
    """Print the OpenClaw skill directory, from an installed wheel or a source checkout."""
    candidates = [Path(sys.prefix) / "share" / "repository-archaeologist" / "skills" / "repository-archaeologist",
                  TOOLS.parent / "skills" / "repository-archaeologist"]
    for candidate in candidates:
        if ((candidate / "SKILL.md").is_file()
                and (candidate / "INTERPRETATION.md").is_file()):
            print(candidate)
            return 0
    raise CliError("repository-archaeologist skill files are not installed; reinstall the package or use a source checkout")


def cmd_portfolio(a):
    out = Path(a.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise CliError("portfolio output directory is not empty: %s" % out)
    out.mkdir(parents=True, exist_ok=True)
    runs = out / "runs"
    corpus_args = ["--work-dir", runs]
    for scan in a.scan or []:
        corpus_args += ["--scan", scan]
    explicit = list(a.repos or [])
    if a.repos_from:
        loaded = json.loads(Path(a.repos_from).read_text(encoding="utf-8"))
        explicit = list(loaded) + explicit
    if explicit:
        if a.scan:
            raise CliError("use either explicit repositories or --scan, not both")
        repos_file = out / "repos.json"
        repos_file.write_text(json.dumps([str(Path(x).expanduser().resolve()) for x in explicit],
                                         indent=2) + "\n", encoding="utf-8", newline="\n")
        corpus_args += ["--repos-from", str(repos_file)]
    for extra in a.include_repos or []:
        corpus_args += ["--include-repos", extra]
    corpus_args += ["--workers", str(a.workers), "--timeout", str(a.timeout),
                    "--restore-timeout", str(a.restore_timeout),
                    "--restore-min-branches", str(a.restore_min_branches)]
    if a.limit:
        corpus_args += ["--limit", str(a.limit)]
    if a.list_only:
        corpus_args += ["--list-only"]
    proc = _run("run_local_corpus.py", corpus_args, echo=True)
    if a.list_only:
        return proc.returncode
    if proc.returncode not in (0,):
        raise CliError("corpus run failed (exit %s); partial results kept at %s" % (
            proc.returncode, runs))
    results = runs / "results.jsonl"
    if not results.is_file():
        raise CliError("corpus produced no results.jsonl")
    report_dir = out / "report"
    rep = _run("qualification_report.py", ["--corpus", "portfolio=%s" % results,
                                           "--out-dir", report_dir])
    if rep.returncode != 0:
        raise CliError("report stage failed (exit %s): %s" % (
            rep.returncode, (rep.stderr or rep.stdout or "").strip()[-400:]))
    summary = json.loads((report_dir / "validation" / "qualification_summary.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for line in
               (report_dir / "validation" / "portfolio_records.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    raw_rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()
                if line.strip()]
    raw_by_sig = {}
    for row in raw_rows:
        sig = row.get("sig") or ""
        if sig:
            raw_by_sig[sig[:12]] = row
    ranked = []
    for index, rec in enumerate(records):
        rid = rec.get("id", "")
        key = rid.split(":", 1)[-1].split("#", 1)[0]
        row = raw_by_sig.get(key, {})
        if index < len(raw_rows) and (raw_rows[index].get("sig") or "")[:12] == key:
            row = raw_rows[index]
        rest = rec.get("restoration") or {}
        disposition = _classify_portfolio(rec)
        patch_count = rest.get("patch_count")
        if patch_count is None:
            patch_count = row.get("restore_patches")
        patch_count = int(patch_count or 0)
        branches = int(rec.get("branches") or 0)
        ranked.append({
            "id": rid,
            "path": row.get("path") or "(redacted)",
            "disposition": disposition,
            "analysis_status": "succeeded" if (rec.get("analysis") or {}).get("succeeded") else "failed_closed",
            "branches": branches,
            "baseline": rec.get("baseline_class"),
            "restoration_class": rest.get("class"),
            "patch_count": patch_count,
            "source_mutated": bool(row.get("mutated", False)),
            "recovery_score": patch_count * 100 + min(branches, 99),
        })
    ranked.sort(key=lambda r: (-r["recovery_score"], -r["branches"], r["id"]))
    for i, item in enumerate(ranked, 1):
        item["rank"] = i
    counts = {"success": 0, "needs_review": 0, "failed_closed": 0}
    for item in ranked:
        counts[item["disposition"]] = counts.get(item["disposition"], 0) + 1
    index = {"schema": SCHEMA_PORTFOLIO, "totals": {"repositories": len(ranked), **counts},
             "report": "report/QUALIFICATION_REPORT.md", "entries": ranked}
    (out / "portfolio_index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n",
                                               encoding="utf-8", newline="\n")
    lines = ["# Repository portfolio", "",
             "%d repositories: %d success, %d need review, %d failed closed." % (
                 len(ranked), counts["success"], counts["needs_review"], counts["failed_closed"]),
             "", "| Rank | Disposition | Branches | Patches | Restoration | Repository |",
             "|---:|---|---:|---:|---|---|"]
    for item in ranked:
        lines.append("| %d | %s | %d | %d | %s | `%s` |" % (
            item["rank"], item["disposition"], item["branches"], item["patch_count"],
            item["restoration_class"] or "-", item["path"]))
    (out / "PORTFOLIO.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"schema": SCHEMA_PORTFOLIO, "output": str(out),
                      "totals": index["totals"]}, indent=2))
    return 0


def cmd_report(a):
    out = Path(a.out_dir).resolve()
    err = None
    for spec in a.corpus:
        if "=" not in spec or not spec.split("=", 1)[0] or not Path(spec.split("=", 1)[1]).is_file():
            err = "corpus must be LABEL=PATH and the path must exist: %s" % spec
            break
    if err:
        raise CliError(err)
    args = []
    for spec in a.corpus:
        args += ["--corpus", spec]
    args += ["--out-dir", out]
    proc = _run("qualification_report.py", args, echo=True)
    return proc.returncode


def cmd_stress(a):
    work = Path(a.work_dir).resolve()
    out = Path(a.out).resolve() if a.out else work / "report"
    if not (work / "manifest.json").is_file():
        proc = _run("stress_corpus.py", ["build", "--work-dir", work,
                                         "--many-branches", a.many_branches],
                    echo=True, timeout=a.build_timeout)
        if proc.returncode != 0:
            return proc.returncode
    args = ["run", "--work-dir", work, "--out", out]
    if a.timeout is not None:
        args += ["--timeout", str(a.timeout)]
    if a.restore_timeout is not None:
        args += ["--restore-timeout", str(a.restore_timeout)]
    if a.only:
        args += ["--only", *a.only]
    proc = _run("stress_corpus.py", args, echo=True)
    if proc.returncode != 0:
        raise CliError("stress corpus reported failures (exit %s); see %s" % (
            proc.returncode, out / "stress_report.json"))
    return 0


def cmd_synthesize(a):
    try:
        result = cross_branch_synthesis.synthesize(
            cross_branch_synthesis.load_report(a.report))
    except cross_branch_synthesis.SynthesisError as exc:
        raise CliError(str(exc)) from exc
    if a.out:
        target = Path(a.out).resolve()
        source = Path(a.report)
        if source.is_dir():
            found = sorted(source.resolve().rglob("report.json"))
            source = found[0] if len(found) == 1 else source
        else:
            source = source.resolve()
        if target == source:
            raise CliError("output must differ from the input report: %s" % target)
        if target.exists():
            raise CliError("output already exists; refusing to overwrite: %s" % target)
        cross_branch_synthesis.write_synthesis(result, a.out)
    print(json.dumps({
        "schema": result["schema"],
        "repository": result["repository"],
        "summary": result["summary"],
        "output": str(Path(a.out).resolve()) if a.out else None,
        "mutates_repository": False,
    }, indent=2, sort_keys=True))
    return 0


def cmd_series(a):
    try:
        manifest = patch_series.build_series(
            a.repo, patch_series.load_synthesis(a.synthesis), a.branch, a.out,
            branch=a.series_branch, check=a.check, timeout=a.timeout)
    except (patch_series.SeriesError, ValueError) as exc:
        raise CliError(str(exc)) from exc
    print(json.dumps({
        "schema": manifest["schema"],
        "series_ok": manifest["series_ok"],
        "validated": manifest["series"]["validated"],
        "summary": manifest["summary"],
        "halted": manifest["halted"],
        "output": str(a.out.resolve()),
        "mutates_repository": False,
    }, indent=2, sort_keys=True))
    if not manifest["series_ok"]:
        raise CliError("series validation failed: %s" % (
            manifest.get("halted") or "not all requested branches were validated"))
    return 0


def cmd_gate(a):
    try:
        result = ci_gate.evaluate(a.dossier, a.repo, a.baseline, a.timeout)
    except ci_gate.GateError as exc:
        raise CliError(str(exc)) from exc
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 2


def build_parser():
    p = argparse.ArgumentParser(prog="ra", description=(
        "RaRa (Repository Archaeologist + Restoration Architect): local-only Git "
        "recovery evidence, dispositions, patches and portfolio analysis. "
        "No network access; stdlib only."))
    p.add_argument("--version", action="version", version="repository-archaeologist " + __version__)
    sub = p.add_subparsers(dest="command", required=True)

    def positive(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise argparse.ArgumentTypeError("must be a positive number")
        if not math.isfinite(x) or x <= 0:
            raise argparse.ArgumentTypeError("must be a finite positive number")
        return x

    def nonnegative_int(v):
        try:
            x = int(v)
        except (TypeError, ValueError):
            raise argparse.ArgumentTypeError("must be an integer")
        if x < 0:
            raise argparse.ArgumentTypeError("must be nonnegative")
        return x

    def positive_int(v):
        x = nonnegative_int(v)
        if x == 0:
            raise argparse.ArgumentTypeError("must be positive")
        return x

    q = sub.add_parser("analyze", help="analyze one repository and emit evidence + exhibit")
    q.add_argument("repo", type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--baseline", default=None,
                   help="baseline branch (default: main, else master, else the branch HEAD points at)")
    q.add_argument("--timeout", type=positive, default=300.0)
    q.set_defaults(func=cmd_analyze)

    q = sub.add_parser("verify", help="re-derive and verify evidence at BASE (marker BASE.commit)")
    q.add_argument("repo", type=Path)
    q.add_argument("--bundle", required=True, type=Path)
    q.add_argument("--baseline", default=None,
                   help="optional expected baseline; must match the receipt when given")
    q.set_defaults(func=cmd_verify)

    q = sub.add_parser("restore", help="distil a restoration plan from verified evidence at BASE (marker BASE.commit)")
    q.add_argument("repo", type=Path)
    q.add_argument("--bundle", required=True, type=Path)
    q.add_argument("--output", required=True, type=Path)
    q.add_argument("--branch", default="restoration/integrated")
    q.add_argument("--timeout", type=positive, default=120.0)
    q.add_argument("--check", nargs=argparse.REMAINDER, default=None)
    q.set_defaults(func=cmd_restore)

    q = sub.add_parser("dossier", help="build a self-contained review dossier for one repository")
    q.add_argument("--temporal-source", type=Path, help="trusted checkout of pinned Scientia temporal reasoning")
    q.add_argument("--historical-dependencies", action="store_true", help="include experimental historical Python dependency evidence")
    q.add_argument("repo", type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--baseline", default=None,
                   help="baseline branch (default: main, else master, else the branch HEAD points at)")
    q.add_argument("--timeout", type=positive, default=300.0)
    q.set_defaults(func=cmd_dossier)

    q = sub.add_parser("skill-path", help="print the OpenClaw skill directory for this installation")
    q.set_defaults(func=cmd_skill_path)

    q = sub.add_parser("portfolio", help="scan local repositories and rank recovery opportunities")
    q.add_argument("repos", nargs="*", help="explicit repository paths")
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--scan", action="append", help="directory tree to scan (repeatable)")
    q.add_argument("--repos-from", help="JSON list of repository paths")
    q.add_argument("--include-repos", action="append", help="explicit extra repository paths")
    q.add_argument("--workers", type=positive_int, default=2)
    q.add_argument("--timeout", type=positive, default=300.0)
    q.add_argument("--restore-timeout", type=positive, default=120.0)
    q.add_argument("--restore-min-branches", type=positive_int, default=2)
    q.add_argument("--limit", type=nonnegative_int, default=0)
    q.add_argument("--list-only", action="store_true")
    q.set_defaults(func=cmd_portfolio)

    q = sub.add_parser("report", help="generate a deterministic qualification report from result corpora")
    q.add_argument("--corpus", action="append", required=True, metavar="LABEL=PATH")
    q.add_argument("--out-dir", required=True, type=Path)
    q.set_defaults(func=cmd_report)

    q = sub.add_parser("stress", help="build and run the hostile local repository stress corpus")
    q.add_argument("--work-dir", required=True, type=Path)
    q.add_argument("--out", type=Path, default=None)
    q.add_argument("--many-branches", type=positive_int, default=850)
    q.add_argument("--only", nargs="+", default=None, help="run only named stress cases")
    q.add_argument("--timeout", type=positive_int, default=None,
                   help="override per-case analysis ceiling (default: manifest value)")
    q.add_argument("--restore-timeout", type=positive_int, default=None,
                   help="override restoration ceiling (default: manifest value)")
    q.add_argument("--build-timeout", type=positive_int, default=300)
    q.set_defaults(func=cmd_stress)

    q = sub.add_parser("synthesize", help="group unrecovered branches into human review clusters")
    q.add_argument("report", type=Path, help="census report.json or directory containing one")
    q.add_argument("--out", type=Path, default=None, help="write synthesis JSON here")
    q.set_defaults(func=cmd_synthesize)

    q = sub.add_parser("series", help="validate an ordered patch series in a disposable clone")
    q.add_argument("--repo", required=True, type=Path)
    q.add_argument("--synthesis", required=True, type=Path)
    q.add_argument("--branch", action="append", required=True,
                   help="branch to apply in order; repeat for each step")
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--series-branch", default="restoration/series")
    q.add_argument("--timeout", type=positive, default=120.0)
    q.add_argument("--check", nargs=argparse.REMAINDER, default=None, metavar="ARG",
                   help="optional validation command run after each step (must be last)")
    q.set_defaults(func=cmd_series)

    q = sub.add_parser("gate", help="CI gate: verify a dossier's digests and re-derive its evidence")
    q.add_argument("--dossier", required=True, type=Path)
    q.add_argument("--repo", type=Path, default=None,
                   help="live repository path if the dossier moved")
    q.add_argument("--baseline", default=None)
    q.add_argument("--timeout", type=positive, default=900.0)
    q.set_defaults(func=cmd_gate)
    return p


def main(argv=None):
    parser = build_parser()
    a = parser.parse_args(argv)
    try:
        return a.func(a)
    except CliError as exc:
        print("ra: %s" % exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("ra: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
