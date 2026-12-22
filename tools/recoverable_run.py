"""Evidence bundle publication: a single atomic directory-visibility transition.

The bundle is complete only after its staged directory becomes visible under its
final name. Uncommitted staging directories are preserved for forensic recovery.
This is filesystem atomic visibility, not independently attested crash durability.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets

from archaeologist_v2 import analyze
from execution_receipt import (capture_execution_context, create_receipt,
                               verify_live_checkpoint, verify_persisted_receipt)
from repo_scope import resolve_baseline

BUNDLE_SCHEMA = "clawmas.archaeologist.evidence-bundle.v1"
FILES = ("report.json", "receipt.json", "commit.json")


def _encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _sync_directory(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _read_commit(bundle):
    try:
        meta = json.loads((bundle / "commit.json").read_bytes())
    except (OSError, ValueError) as exc:
        raise ValueError("Invalid bundle manifest: %s" % exc) from exc
    files = meta.get("files") if isinstance(meta, dict) else None
    if (not isinstance(meta, dict) or meta.get("schema") != BUNDLE_SCHEMA or
            not isinstance(files, dict) or set(files) != {"report.json", "receipt.json"}):
        raise ValueError("Unsupported or incomplete bundle manifest")
    for name in ("report.json", "receipt.json"):
        f = bundle / name
        if f.is_symlink() or not f.is_file():
            raise ValueError("Bundle member missing or linked")
        digest = files.get(name)
        if not isinstance(digest, str) or len(digest) != 64:
            raise ValueError("Bundle member digest is malformed")
        if hashlib.sha256(f.read_bytes()).hexdigest() != digest:
            raise ValueError("Bundle member digest mismatch")
    return meta


def committed_bundle_path(bundle_path):
    target = Path(bundle_path).absolute()
    marker = target.with_name(target.name + ".commit")
    if not marker.is_file() or marker.is_symlink():
        raise ValueError("No committed evidence marker")
    try:
        metadata = json.loads(marker.read_bytes())
    except (OSError, ValueError) as exc:
        raise ValueError("Invalid committed evidence marker: %s" % exc) from exc
    if not isinstance(metadata, dict):
        raise ValueError("Invalid committed evidence marker")
    stage_name = metadata.get("stage")
    if (not isinstance(stage_name, str) or
            not stage_name.startswith(".archaeology-bundle-") or
            "/" in stage_name or "\\" in stage_name):
        raise ValueError("Invalid committed stage identity")
    stage = target.parent / stage_name
    if not stage.is_dir() or stage.is_symlink():
        raise ValueError("Committed stage unavailable")
    if (stage / "commit.json").read_bytes() != marker.read_bytes():
        raise ValueError("Committed stage marker mismatch")
    return stage


def verify_bundle(repo, bundle_path, *, rederive=True, expected_baseline=None):
    bundle = committed_bundle_path(bundle_path)
    meta = _read_commit(bundle)
    report_bytes = (bundle / "report.json").read_bytes()
    try:
        receipt = json.loads((bundle / "receipt.json").read_bytes())
    except (OSError, ValueError) as exc:
        raise ValueError("Invalid receipt: %s" % exc) from exc
    if not isinstance(receipt, dict):
        raise ValueError("Invalid receipt")
    if receipt.get("pre_execution_context_matched") is not True:
        raise ValueError("Receipt lacks pre-execution context")
    if expected_baseline is not None and receipt.get("baseline") != expected_baseline:
        raise ValueError("Requested baseline %r does not match receipt baseline %r"
                         % (expected_baseline, receipt.get("baseline")))
    verify_persisted_receipt(repo, report_bytes, receipt)
    if meta.get("report_sha256") != receipt.get("sha256"):
        raise ValueError("Commit and receipt report digests disagree")
    if rederive:
        # The receipt chain proves internal consistency only; anyone able to write
        # the bundle could recompute every digest. Re-derive the report from the
        # live repository and require byte identity, so a self-consistent but
        # fabricated report cannot be verified. The live reference snapshot is
        # re-checked afterwards to bound the derivation window.
        live = Path(repo).resolve(strict=True)
        if _encode(analyze(live, receipt.get("baseline"))) != report_bytes:
            raise ValueError("Report content differs from live re-derivation")
        verify_live_checkpoint(live, report_bytes, receipt)
    return receipt


def run(repo, bundle_path, baseline=None, *, interruption=None):
    repo = Path(repo).resolve(strict=True)
    if baseline is None:
        try:
            baseline = resolve_baseline(repo, None)
        except (ValueError, OSError) as exc:
            raise ValueError("cannot resolve baseline branch: %s" % exc) from exc
    bundle = Path(bundle_path).absolute()
    parent = bundle.parent.resolve(strict=True)
    if (parent / bundle.name).is_relative_to(repo):
        raise ValueError("Evidence destination must be outside repository")
    if bundle.exists() or bundle.is_symlink():
        raise FileExistsError(bundle)
    if not bundle.name or bundle.name in (".", ".."):
        raise ValueError("Invalid evidence bundle name")
    if interruption not in (None, "after_report", "after_receipt", "before_commit", "after_commit"):
        raise ValueError("Unsupported interruption point")
    # A new staging directory is private to this run and never reused.
    stage = parent / (".archaeology-bundle-" + secrets.token_hex(16))
    stage.mkdir(mode=0o700)
    try:
        context = capture_execution_context(repo)
        report = analyze(repo, baseline)
        report_bytes = _encode(report)
        receipt = create_receipt(repo, report_bytes, baseline,
                                 execution_context=context)
        if capture_execution_context(repo) != context:
            raise ValueError("Execution context changed before publication")
        _write_new(stage / "report.json", report_bytes)
        if interruption == "after_report":
            raise RuntimeError("Injected interruption after report")
        receipt_bytes = _encode(receipt)
        _write_new(stage / "receipt.json", receipt_bytes)
        if interruption == "after_receipt":
            raise RuntimeError("Injected interruption after receipt")
        marker = {"schema": BUNDLE_SCHEMA, "stage": stage.name,
                  "report_sha256": receipt["sha256"],
                  "files": {"report.json": hashlib.sha256(report_bytes).hexdigest(),
                            "receipt.json": hashlib.sha256(receipt_bytes).hexdigest()}}
        _write_new(stage / "commit.json", _encode(marker))
        _read_commit(stage)
        _sync_directory(stage)
        if interruption == "before_commit":
            raise RuntimeError("Injected interruption before commit")
        if capture_execution_context(repo) != context:
            raise ValueError("Execution context changed before atomic visibility")
        # Commit through an exclusive hard link to a marker in the already
        # complete staging directory. This is an atomic no-overwrite visibility
        # transition. The published marker is the ONLY committed evidence root.
        commit_path = parent / (bundle.name + ".commit")
        if bundle.exists() or bundle.is_symlink() or commit_path.exists() or commit_path.is_symlink():
            raise FileExistsError("Evidence destination already occupied")
        os.link(stage / "commit.json", commit_path)
        _sync_directory(parent)
        if interruption == "after_commit":
            raise RuntimeError("Injected interruption after commit visibility")
        return verify_bundle(repo, bundle)
    except BaseException:
        # Preserve incomplete, unpublished stage for inspection; no deletion.
        raise


if __name__ == "__main__":
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--verify", action="store_true",
                        help="Verify an already committed evidence bundle, re-deriving the report from the live repository without creating files")
    args = parser.parse_args()
    try:
        result = (verify_bundle(args.repo, args.bundle, expected_baseline=args.baseline)
                  if args.verify else run(args.repo, args.bundle, args.baseline))
    except (OSError, ValueError) as exc:
        print("recoverable_run: %s" % exc, file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result, sort_keys=True))
