"""Coordinate the existing archaeology tools without shell interpolation."""
import argparse
import math
import hashlib
import json
from pathlib import Path
import subprocess
import winhide
import repo_scope
import sys


def _sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _positive_timeout(value):
    try:
        timeout = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("timeout must be a positive number") from exc
    if not math.isfinite(timeout) or timeout <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive number")
    return timeout


def _collect_evidence(out):
    """Return digest-bound committed evidence metadata, or an error."""
    marker = out / "evidence.commit"
    if not marker.is_file() or marker.is_symlink():
        return None, "committed evidence marker is missing"
    try:
        metadata = json.loads(marker.read_bytes())
        stage_name = metadata.get("stage")
        if (not isinstance(stage_name, str)
                or not stage_name.startswith(".archaeology-bundle-")
                or "/" in stage_name or "\\" in stage_name):
            raise ValueError("invalid committed stage identity")
        stage = out / stage_name
        if not stage.is_dir() or stage.is_symlink():
            raise ValueError("committed evidence stage is unavailable")
        commit = stage / "commit.json"
        if not commit.is_file() or commit.is_symlink():
            raise ValueError("committed evidence manifest is missing")
        if commit.read_bytes() != marker.read_bytes():
            raise ValueError("committed marker and manifest differ")
        files = {}
        for name in ("report.json", "receipt.json", "commit.json"):
            candidate = stage / name
            if not candidate.is_file() or candidate.is_symlink():
                raise ValueError(f"committed evidence member missing: {name}")
            files[f"{stage_name}/{name}"] = _sha256_file(candidate)
        recorded = json.loads(commit.read_bytes())
        if recorded.get("files") != {"report.json": _sha256_file(stage / "report.json"),
                                     "receipt.json": _sha256_file(stage / "receipt.json")}:
            raise ValueError("committed manifest member digests disagree")
        receipt = json.loads((stage / "receipt.json").read_bytes())
        if receipt.get("pre_execution_context_matched") is not True:
            raise ValueError("committed receipt lacks pre-execution context")
        if not (metadata.get("report_sha256") == receipt.get("sha256")
                == _sha256_file(stage / "report.json")):
            raise ValueError("committed report digest chain disagrees")
        return {"stage": stage_name, "files": files}, None
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return None, str(exc)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--baseline", default=None,
                   help="baseline branch (default: main, else master, else the branch HEAD points at)")
    p.add_argument("--metadata-base", help="Authorized metadata endpoint; run inside OpenShell")
    p.add_argument("--timeout", type=_positive_timeout, default=300.0,
                   help="Maximum seconds allowed for each child step (default: 300)")
    a = p.parse_args()
    try:
        repo = repo_scope.repository_root(a.repo)
        baseline = repo_scope.resolve_baseline(repo, a.baseline)
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    out = a.output.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        p.error("output must be separate from source")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.mkdir(parents=False, exist_ok=False)
    except FileExistsError:
        p.error(f"output already exists; refusing to overwrite: {out}")
    except OSError as exc:
        p.error(f"output directory cannot be created: {exc}")
    tools = Path(__file__).resolve().parent
    bundle = out / "evidence"
    common = ["--repo", str(repo), "--bundle", str(bundle)]
    steps = [
        ("analysis", "recoverable_run.py", common + ["--baseline", baseline]),
        ("verification", "recoverable_run.py", common + ["--verify"]),
        ("exhibit", "render_evidence_brief.py", common + ["--out", str(out / "exhibit.html")]),
    ]
    if a.metadata_base:
        steps.append(("metadata_witness", "openshell_egress_witness.py", ["--base", a.metadata_base]))
    results = []
    interrupted = False
    timed_out = False
    for name, script, args in steps:
        log_path = out / (name + ".log")
        try:
            with log_path.open("xb") as log:
                result = winhide.run([sys.executable, str(tools / script), *args],
                                        stdout=log, stderr=subprocess.STDOUT, check=False,
                                        timeout=a.timeout)
        except subprocess.TimeoutExpired:
            results.append({"step": name, "exit_code": None,
                            "timed_out": True, "timeout_seconds": a.timeout})
            timed_out = True
            break
        except KeyboardInterrupt:
            # Preserve partial evidence and record the interruption point.
            results.append({"step": name, "exit_code": None, "interrupted": True})
            interrupted = True
            break
        except OSError as exc:
            # Launch failures are recorded, never silently lost; partial evidence preserved.
            results.append({"step": name, "exit_code": None, "launch_error": str(exc)})
            break
        results.append({"step": name, "exit_code": result.returncode})
        if result.returncode:
            break
    # Bind digests of every produced artifact so the summary is independently
    # checkable against the evidence it describes.
    artifact_names = [name + ".log" for name, _, _ in steps]
    artifact_names += ["evidence.commit", "exhibit.html"]
    digests = {}
    for rel in artifact_names:
        candidate = out / rel
        if candidate.is_file() and not candidate.is_symlink():
            digests[rel] = _sha256_file(candidate)
    evidence, evidence_error = _collect_evidence(out)
    if evidence:
        digests.update(evidence["files"])
    steps_ok = (not interrupted and not timed_out and len(results) == len(steps)
                and all(r["exit_code"] == 0 for r in results))
    success = steps_ok and evidence is not None
    summary = {"success": success, "baseline": baseline, "steps": results,
               "interrupted": interrupted,
               "timed_out": timed_out,
               "report": "evidence.commit",
               "report_path": (f'{evidence["stage"]}/report.json' if evidence else None),
               "evidence": {"valid": evidence is not None,
                            "stage": evidence["stage"] if evidence else None,
                            "error": evidence_error},
               "artifact_digests": digests,
               "native_execution_verified": False,
               "authority_attested": False}
    with (out / "workflow.json").open("x", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
