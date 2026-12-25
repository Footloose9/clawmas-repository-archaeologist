"""Extract historical candidate identities from an intact RaRa dossier.

Integrity is not authorship or live-currentness. No repository is opened.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

import ci_gate
from temporal_reconciliation import identity


def inventory(dossier, repository):
    root = Path(dossier).resolve()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    problems = ci_gate.check_manifest(root, manifest)
    problems += ci_gate.check_invariants(manifest, root)
    if problems:
        raise ValueError("dossier integrity failure: " + "; ".join(problems))
    restoration = manifest["restoration"]
    if restoration["manifest"] != "restoration/manifest.json":
        raise ValueError("unexpected restoration manifest path")
    raw = (root / "restoration" / "manifest.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != restoration["manifest_sha256"]:
        raise ValueError("restoration manifest digest mismatch")
    plan = json.loads(raw)
    baseline = plan["archaeology"]["baseline_head"]
    patches = {p["path"]: p["sha256"] for p in restoration["patches"]}
    rows = []
    seen = set()
    for entry in plan["entries"]:
        if entry["disposition"] != "restoration_candidate":
            continue
        row = {"repository": repository, "baseline": baseline,
               "candidate": entry["head"], "branch": entry["branch"]}
        key = identity(row)
        if key in seen:
            raise ValueError("duplicate candidate identity")
        seen.add(key)
        patch = entry["patch"]
        if not isinstance(patch, str):
            raise ValueError("candidate has no patch")
        path = PurePosixPath(patch)
        if len(path.parts) != 2 or path.parts[0] != "patches" or path.parts[1] in (".", "..") or "\\" in patch:
            raise ValueError("unexpected candidate patch path")
        relative = "restoration/" + patch
        expected = patches.get(relative)
        actual = hashlib.sha256((root / relative).read_bytes()).hexdigest()
        if expected != actual:
            raise ValueError("candidate patch digest mismatch")
        row.update(patch_sha256=actual, restoration_manifest_sha256=digest)
        rows.append(row)
    return {"schema": "repository-archaeologist.temporal-inventory.v1",
            "integrity_checked": True, "repository_identity_caller_supplied": True,
            "live_rederived": False, "evidence_authenticated": False,
            "candidates": sorted(rows, key=lambda r: (r["candidate"], r["branch"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dossier")
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    try:
        result = inventory(args.dossier, args.repository)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
