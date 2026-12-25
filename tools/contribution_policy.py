"""Read-only discovery of contribution policy at an exact Git revision."""
import re
import subprocess

def discover(repo, revision):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("exact revision required")
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args])
    if git("cat-file","-t",revision).strip()!=b"commit":
        raise ValueError("commit required")
    paths=git("ls-tree","-r","--name-only","-z",revision).decode().split("\0")
    policy=[p for p in paths if p in (".gitignore","CONTRIBUTING.md","AGENTS.md","PUBLICATION_POLICY.md","tests/contribution_integrity.py") or p.startswith(".github/workflows/")]
    return {"revision":revision,"policy_paths":sorted(policy),
            "native_guard_present":"tests/contribution_integrity.py" in policy,
            "historical_admission":"unknown",
            "integration_authorized":False,
            "required_checks":["inspect_native_policy","evaluate_introduction_history","run_native_required_checks"]}
