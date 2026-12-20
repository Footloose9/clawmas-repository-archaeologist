#!/usr/bin/env python3
"""Independent synthetic ground truth for conflicting Git histories and byte identity.

The fixture is created only in a previously empty directory. It never touches
or imports source code from a user's research repositories.
"""
import argparse
import json
from pathlib import Path
from generate_fixture import run, put


BASE = {
    "src/core.py": "RELEASE = 'stable'\n",
    "docs/record.txt": "archival record\n",
    "data/constant.txt": "identical shared payload\n",
    "README.md": "Synthetic judge evaluation repository.\n",
}
EXPECTED_LINEAGE = {
    "ancestor-snapshot": "tip_ancestor_of_baseline",
    "same-head": "same_head",
    "diverged-feature": "diverged_from_baseline",
    "same-path-conflict": "baseline_ancestor_of_tip",
    "unique-feature": "baseline_ancestor_of_tip",
    "exact-duplicate": "baseline_ancestor_of_tip",
    "exact-relocation": "baseline_ancestor_of_tip",
    "history-reverted": "baseline_ancestor_of_tip",
    "parallel-alt-a": "baseline_ancestor_of_tip",
    "parallel-alt-b": "baseline_ancestor_of_tip",
}


def create(destination):
    root = Path(destination).resolve()
    if root.exists() and any(root.iterdir()):
        raise ValueError("Fixture destination is not empty; refusing overwrite or deletion")
    root.mkdir(parents=True, exist_ok=True)
    run(root, "init", "-b", "main")
    run(root, "config", "user.name", "Synthetic Judge Fixture")
    run(root, "config", "user.email", "judge-fixture@example.invalid")
    for relative, body in BASE.items():
        put(root, relative, body)
    run(root, "add", ".")
    run(root, "commit", "-m", "synthetic common ancestor")
    common = run(root, "rev-parse", "HEAD")
    run(root, "branch", "ancestor-snapshot", common)
    put(root, "src/core.py", "RELEASE = 'stable-v2'\n")
    put(root, "docs/stage.txt", "main-only metadata\n")
    run(root, "add", ".")
    run(root, "commit", "-m", "synthetic current baseline")
    run(root, "branch", "same-head", "main")

    def branch(name, modifications, *, from_ref="main", removes=(), revert=False):
        run(root, "switch", "-c", name, from_ref)
        for relative in removes:
            (root / relative).unlink()
        for relative, body in modifications.items():
            put(root, relative, body)
        run(root, "add", "-A")
        run(root, "commit", "-m", f"synthetic {name}")
        if revert:
            put(root, "src/core.py", "RELEASE = 'stable-v2'\n")
            run(root, "add", "-A")
            run(root, "commit", "-m", f"synthetic {name} restored tree")
        run(root, "switch", "main")

    branch("diverged-feature", {"src/core.py": "RELEASE = 'forked'\n"}, from_ref="ancestor-snapshot")
    branch("same-path-conflict", {"src/core.py": "RELEASE = 'conflicting'\n"})
    branch("unique-feature", {"features/search.py": "def search(item):\n    return item\n"})
    branch("exact-duplicate", {"copies/constant.txt": BASE["data/constant.txt"]})
    branch("exact-relocation", {"archive/record.txt": BASE["docs/record.txt"]}, removes=("docs/record.txt",))
    branch("history-reverted", {"src/core.py": "RELEASE = 'temporary'\n"}, revert=True)
    branch("parallel-alt-a", {"plugins/alpha.py": "def signal():\n    return 7\n"})
    branch("parallel-alt-b", {"plugins/beta.py": "def signal():\n    return 7\n"})

    return {
        "schema": "clawmas.synthetic.judge-ground-truth.v1",
        "repo": str(root),
        "baseline_files": len(BASE) + 1,
        "expected_lineage": EXPECTED_LINEAGE,
        "expected_relocation": {"branch": "exact-relocation", "from_path": "docs/record.txt", "to_path": "archive/record.txt"},
        "expected_exact_equivalence": ["parallel-alt-a", "parallel-alt-b"],
        "authority_effect": "NONE",
        "source": "entirely invented synthetic code and history; no third-party source copied",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True)
    args = p.parse_args()
    print(json.dumps(create(args.repo), sort_keys=True))
