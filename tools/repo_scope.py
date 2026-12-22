"""Canonical Git repository root and baseline resolution (stdlib only).

Every entrypoint resolves the analysed repository with ``git rev-parse
--show-toplevel`` before any separation check or output creation, so a
subdirectory can never smuggle an output tree inside the examined repository.
Baselines default to the repository's real default branch instead of assuming
``main``: ``main`` when present, else ``master``, else the branch HEAD points
at, else the only local branch; otherwise the caller must be explicit.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def git_executable():
    native = Path(r"C:\Program Files\Git\cmd\git.exe")
    if sys.platform == "win32" and native.is_file():
        return str(native)
    found = shutil.which("git")
    if not found:
        raise ValueError("git executable not found")
    return found


def git_environment():
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"})
    return env


def git_read(path, *args, timeout=90):
    proc = subprocess.run(
        [git_executable(), "-c", "safe.directory=*", "-c", "core.autocrlf=false",
         "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
         "-C", str(path), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, env=git_environment())
    if proc.returncode:
        raise ValueError("git %s failed: %s" % (" ".join(args), (proc.stderr or "").strip()[:300]))
    return proc.stdout


def repository_root(path):
    """Return the canonical Git top-level for ``path`` (a file or directory inside it)."""
    candidate = Path(path).resolve()
    if not candidate.exists():
        raise ValueError("repository unavailable: %s" % candidate)
    return Path(git_read(candidate, "rev-parse", "--show-toplevel").strip()).resolve(strict=True)


def local_branches(root):
    out = git_read(root, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    return sorted(line.strip() for line in out.splitlines() if line.strip())


def resolve_baseline(root, requested=None):
    """Resolve the baseline branch for ``root``.

    ``None`` or ``"auto"`` means infer the default branch. An explicit name
    must exist as a local branch, otherwise ValueError names what is available.
    """
    branches = local_branches(root)
    if requested is not None and requested != "auto":
        if requested in branches:
            return requested
        raise ValueError("baseline branch %r not found; local branches: %s" % (
            requested, ", ".join(branches)[:300] or "(none)"))
    for candidate in ("main", "master"):
        if candidate in branches:
            return candidate
    try:
        head = git_read(root, "symbolic-ref", "-q", "--short", "HEAD").strip()
    except (ValueError, subprocess.SubprocessError):
        head = ""
    if head and head in branches:
        return head
    if len(branches) == 1:
        return branches[0]
    raise ValueError("cannot infer a baseline branch; pass --baseline explicitly (local branches: %s)" % (
        ", ".join(branches)[:300] or "(none)"))
