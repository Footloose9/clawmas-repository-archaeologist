#!/usr/bin/env python3
"""Synthetic 432-file experiment variants from operational failure categories.

No source, paths or identities from any private research repository are copied.
Uses the existing deterministic fixture helpers and never overwrites a source.
"""
import argparse
import json
from pathlib import Path
from generate_fixture import run, put

SHARED_FILE_COUNT = 429
SCENARIOS = {
    "timeout-budget": {
        "controls/process_identity.py": "IDENTITY_QUERY_TIMEOUT_MS = 10000\n",
    },
    "dual-budget": {
        "controls/process_identity.py": "IDENTITY_QUERY_TIMEOUT_MS = 10000\n",
        "controls/retirement_budget.py": "RETIREMENT_MAXIMUM_MS = 10000\n",
    },
    "phase-observability": {
        "controls/queue_observer.py": 'def observe():\n    log_phase("before_witness")\n    return "baseline"\n',
    },
}


def create(repo):
    root = Path(repo).resolve()
    if root.exists() and any(root.iterdir()):
        raise ValueError("Fixture destination is not empty; refusing overwrite or deletion")
    root.mkdir(parents=True, exist_ok=True)
    run(root, "init", "-b", "main")
    run(root, "config", "user.name", "Synthetic Operational Fixture")
    run(root, "config", "user.email", "fixture@example.invalid")
    for i in range(SHARED_FILE_COUNT):
        put(root, f"modules/shared_{i:03d}.py", f"VALUE = {i}\n")
    put(root, "controls/process_identity.py", "IDENTITY_QUERY_TIMEOUT_MS = 2000\n")
    put(root, "controls/retirement_budget.py", "RETIREMENT_MAXIMUM_MS = 2000\n")
    put(root, "controls/queue_observer.py", 'def observe():\n    return "baseline"\n')
    run(root, "add", ".")
    run(root, "commit", "-m", "synthetic 432-file reference")
    for branch, modifications in SCENARIOS.items():
        run(root, "switch", "-c", branch, "main")
        for relative_path, body in modifications.items():
            put(root, relative_path, body)
        run(root, "add", ".")
        run(root, "commit", "-m", f"synthetic {branch}")
    run(root, "switch", "main")
    return {
        "schema": "clawmas.synthetic.operational-shape.v1",
        "repo": str(root),
        "baseline_files": SHARED_FILE_COUNT + 3,
        "expected_differences": {name: len(paths) for name, paths in SCENARIOS.items()},
        "source": "synthetic abstraction; no original proprietary code copied",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    args = parser.parse_args()
    print(json.dumps(create(args.repo), sort_keys=True))
