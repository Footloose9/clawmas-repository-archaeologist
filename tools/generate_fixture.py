#!/usr/bin/env python3
"""Generate deterministic case types, but never fixed commit hashes or timestamps."""
import argparse
import json
import subprocess
import winhide
from pathlib import Path


def run(repo, *args):
    return winhide.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def put(repo, name, content):
    target = repo / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def create(repo):
    repo = Path(repo).resolve()
    if repo.exists() and any(repo.iterdir()):
        raise ValueError("Fixture destination is not empty; refusing to modify or delete it")
    repo.mkdir(parents=True, exist_ok=True)
    run(repo, "init", "-b", "main")
    run(repo, "config", "user.name", "Clawmas Fixture")
    run(repo, "config", "user.email", "fixture@example.invalid")
    put(repo, "README.md", "Synthetic test repository; no private data.\n")
    put(repo, "engine.py", "def score(x):\n    return x * 2\n")
    put(repo, "common.txt", "reused-constant-v1\n")
    run(repo, "add", ".")
    run(repo, "commit", "-m", "baseline")
    base = run(repo, "rev-parse", "HEAD")
    scenarios = [
        ("feature-search", "feature/search.py", "def find(items, term):\n    return [x for x in items if term in x]\n", "recoverable unique search"),
        ("feature-conflict", "engine.py", "def score(x):\n    return x * 3\n", "same name, different contents"),
        ("feature-duplicate", "copy-of-common.txt", "reused-constant-v1\n", "new path, exact duplicate contents"),
        ("feature-alternate", "feature/search.py", "def find(items, term):\n    return tuple(x for x in items if term in x)\n", "parallel distinct search implementation"),
    ]
    for branch, filename, content, note in scenarios:
        run(repo, "switch", "-c", branch, "main")
        put(repo, filename, content)
        run(repo, "add", ".")
        run(repo, "commit", "-m", note)
    run(repo, "switch", "main")
    return {"base": base, "branches": [row[0] for row in scenarios], "repo": str(repo)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True)
    args = p.parse_args()
    print(json.dumps(create(args.repo), indent=2))
