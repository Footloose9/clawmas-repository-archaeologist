"""Live judge console for the Repository Archaeologist.

A local, loopback-only presentation layer over the shipped tools. It never
mutates a repository or an evidence bundle: it invokes the official scripts
(``generate_judge_ground_truth.py``, ``run_workflow.py``,
``recoverable_run.py --verify``) in a private temporary directory and serves
their real output to the browser as it happens.

Usage::

    python tools/judge_console.py            # http://127.0.0.1:8765
    python tools/judge_console.py --open --port 8765
"""
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import winhide
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, urlsplit

TOOLS = Path(__file__).resolve().parent
CANDIDATE = TOOLS.parent
def _assets_dir():
    """Locate console assets in an installed wheel or in a source checkout."""
    try:
        from importlib.resources import files
        packaged = Path(str(files("judge_console_assets")))
        if (packaged / "index.html").is_file():
            return packaged
    except (ImportError, ModuleNotFoundError, TypeError, ValueError):
        pass
    return TOOLS / "judge_console_assets"


ASSETS = _assets_dir()
STEP_FILES = (
    ("analysis.log", 2, "Census analysis (read-only Git census)"),
    ("verification.log", 3, "Independent verification (re-derives from live repo)"),
    ("exhibit.html", 4, "Offline evidence exhibit rendered"),
    ("evidence.commit", 4, "Evidence bundle committed atomically"),
)
JOBS = {}
JOBS_LOCK = threading.Lock()
RUN_SLOT = threading.BoundedSemaphore(1)   # one analysis job at a time per console
JOB_DEADLINE_LOCAL = 1200                  # seconds; outer watchdog, not just inner --timeout
JOB_DEADLINE_FIXTURE = 600
_GIT_PROBED = False
GIT_DIR = None


def _resolve_git_dir():
    """Return the directory of a git executable this process can actually launch."""
    candidates = []
    if os.name == "nt":
        # Prefer the machine's native Git before any bundled or shimmed copy on PATH.
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                candidates.append(os.path.join(base, "Git", "cmd", "git.exe"))
                candidates.append(os.path.join(base, "Programs", "Git", "cmd", "git.exe"))
    found = shutil.which("git")
    if found:
        candidates.append(found)
    base_env = dict(os.environ)
    base_env["PYTHONUNBUFFERED"] = "1"
    for cand in candidates:
        try:
            probe = winhide.run([cand, "--version"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace",
                                   timeout=15, env=base_env)
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0 and probe.stdout.startswith("git version"):
            return os.path.dirname(cand)
    return None


def _child_env():
    """Environment for tool subprocesses: unbuffered Python, and a working git first on PATH."""
    global GIT_DIR, _GIT_PROBED
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    if not _GIT_PROBED:
        GIT_DIR = _resolve_git_dir()
        _GIT_PROBED = True
    if GIT_DIR and not env.get("PATH", "").lower().startswith(GIT_DIR.lower()):
        env["PATH"] = GIT_DIR + os.pathsep + env.get("PATH", "")
    return env


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Job:
    def __init__(self, workdir):
        self.id = uuid.uuid4().hex[:12]
        self.dir = Path(workdir)
        self.events = []
        self.done = False
        self.rc = None
        self.cond = threading.Condition()
        self.op_lock = threading.Lock()     # serialises analysis/restore/verify/forge per job
        self.published = set()
        self.started = time.time()
        self.source = None          # absolute path to a real local repository, if any
        self.baseline = "main"
        self.local = False
        self.branch_names = []

    def repo_path(self):
        return self.source if self.source is not None else (self.dir / "source")

    def emit(self, event):
        event = dict(event)
        event["t"] = round(time.time() - self.started, 3)
        with self.cond:
            self.events.append(event)
            self.cond.notify_all()

    def finish(self, rc):
        self.rc = rc
        self.done = True
        with self.cond:
            self.cond.notify_all()


def _inspect_local_repo(path):
    """Validate a local Git repository without mutating it.

    Returns ``(repo_path, baseline, branches, head)`` or raises ``ValueError``
    with a human-readable reason. Works from local refs only: no remote, no
    hosting API, no ``gh``.
    """
    raw = (path or "").strip().strip('"')
    if not raw:
        raise ValueError("repository path is empty")
    root = Path(raw).expanduser()
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"cannot resolve path: {exc}")
    if not root.is_dir():
        raise ValueError("path is not a directory")
    env = _child_env()
    git = (os.path.join(GIT_DIR, "git.exe" if os.name == "nt" else "git")
           if GIT_DIR else (shutil.which("git") or "git"))

    def run(*args, timeout=20):
        try:
            return winhide.run([git, "-c", "safe.directory=*", "-C", str(root), *args],
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f"git probe failed: {exc}") from exc

    try:
        probe = run("rev-parse", "--git-dir")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"git probe failed: {exc}")
    if probe.returncode != 0:
        raise ValueError("not a Git repository (git rev-parse failed)")
    bare = run("rev-parse", "--is-bare-repository")
    if bare.returncode == 0 and bare.stdout.strip() == "true":
        raise ValueError("bare repositories have no working tree to inspect; point at a working clone")
    top = run("rev-parse", "--show-toplevel")
    if top.returncode != 0 or not top.stdout.strip():
        raise ValueError("cannot resolve the repository top-level directory")
    root = Path(top.stdout.strip()).resolve(strict=True)
    refs = run("for-each-ref", "--format=%(refname:short)", "refs/heads", timeout=30)
    if refs.returncode != 0:
        raise ValueError("cannot read local branches: " + (refs.stderr or "").strip()[:200])
    branches = [b.strip() for b in refs.stdout.splitlines() if b.strip()]
    if not branches:
        raise ValueError("repository has no local branches to census")
    head_probe = run("symbolic-ref", "--short", "-q", "HEAD")
    head = head_probe.stdout.strip() if head_probe.returncode == 0 else ""
    if "main" in branches:
        baseline = "main"
    elif "master" in branches:
        baseline = "master"
    elif head and head in branches:
        baseline = head
    else:
        baseline = sorted(branches)[0]
    return root, baseline, branches, head


def _pump(stream, job, step):
    try:
        for line in iter(stream.readline, ""):
            text = line.rstrip("\r\n")
            if text:
                job.emit({"type": "log", "step": step, "line": text[:600]})
    finally:
        try:
            stream.close()
        except OSError:
            pass


def run_job(job):
    if not job.op_lock.acquire(blocking=False):
        job.emit({"type": "error", "message": "another operation is already running for this job"})
        job.emit({"type": "done", "rc": 1, "seconds": 0.0, "success": False, "job": job.id})
        job.finish(1)
        return
    try:
        _run_job_body(job)
    finally:
        job.op_lock.release()


def _run_job_body(job):
    job.started = time.time()
    src = job.repo_path()
    out = job.dir / "out"
    proc = None
    try:
        if job.local:
            job.emit({"type": "step", "step": 0, "label": "Local Git repository inspection (read-only)", "status": "start"})
            job.emit({"type": "step", "step": 0, "label": "Local Git repository inspection (read-only)", "status": "done",
                      "seconds": 0.0, "rc": 0, "detail": "baseline %s · %d local branch(es)" % (job.baseline, len(job.branch_names))})
            job.emit({"type": "log", "step": 0, "line": "local repository: %s" % job.source})
            job.emit({"type": "log", "step": 0, "line": "baseline branch: %s | local branches: %d" % (job.baseline, len(job.branch_names))})
        else:
            job.emit({"type": "step", "step": 0, "label": "Synthetic repository fixture", "status": "start"})
            t0 = time.time()
            r = winhide.run(
                [sys.executable, str(TOOLS / "generate_judge_ground_truth.py"), "--repo", str(src)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=180, env=_child_env(),
            )
            job.emit({"type": "step", "step": 0, "label": "Synthetic repository fixture", "status": "done",
                      "seconds": round(time.time() - t0, 2), "rc": r.returncode,
                      "detail": (r.stdout or r.stderr).strip()[:400]})
            if r.returncode != 0:
                detail = (r.stderr or r.stdout or "").strip()[-400:]
                job.emit({"type": "error", "message": "fixture generation failed: " + (detail or "rc %s" % r.returncode)})
                job.emit({"type": "done", "rc": r.returncode, "seconds": round(time.time() - job.started, 2),
                          "success": False, "job": job.id})
                job.finish(r.returncode)
                return
        job.emit({"type": "step", "step": 1, "label": "run_workflow.py orchestration (official wrapper)", "status": "start"})
        wf_cmd = [sys.executable, str(TOOLS / "run_workflow.py"), "--repo", str(src),
                  "--output", str(out), "--baseline", job.baseline]
        if job.local:
            wf_cmd += ["--timeout", "900"]
        proc = winhide.Popen(
            wf_cmd,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace",
            env=_child_env(),
        )
        pump = threading.Thread(target=_pump, args=(proc.stdout, job, 1), daemon=True)
        pump.start()
        deadline = time.time() + (JOB_DEADLINE_LOCAL if job.local else JOB_DEADLINE_FIXTURE)
        timed_out = False
        while proc.poll() is None:
            if time.time() > deadline:
                timed_out = True
                proc.kill()           # terminates the whole job-object tree
                break
            if out.is_dir():
                for name, step, label in STEP_FILES:
                    key = (step, name)
                    if key not in job.published and (out / name).exists():
                        job.published.add(key)
                        job.emit({"type": "step", "step": step, "label": label, "status": "done",
                                  "file": name})
            time.sleep(0.08)
        pump.join(timeout=2)
        if timed_out:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            job.emit({"type": "error", "message": "analysis exceeded the console watchdog (%ds); process tree terminated" % int(deadline - job.started)})
            job.emit({"type": "done", "rc": 1, "seconds": round(time.time() - job.started, 2),
                      "success": False, "job": job.id})
            job.finish(1)
            return
        if out.is_dir():
            for name, step, label in STEP_FILES:
                key = (step, name)
                if key not in job.published and (out / name).exists():
                    job.published.add(key)
                    job.emit({"type": "step", "step": step, "label": label, "status": "done",
                              "file": name})
        rcf = proc.returncode
        job.emit({"type": "step", "step": 1, "label": "run_workflow.py orchestration (official wrapper)", "status": "done", "rc": rcf})
        wf = None
        if (out / "workflow.json").is_file():
            wf = json.loads((out / "workflow.json").read_text(encoding="utf-8"))
            job.emit({"type": "workflow", "workflow": wf})
        job.emit({"type": "done", "rc": rcf, "seconds": round(time.time() - job.started, 2),
                  "success": bool(wf and wf.get("success")), "job": job.id})
        job.finish(rcf)
    except Exception as exc:  # pragma: no cover - defensive
        if proc is not None and proc.poll() is None:
            proc.kill()
        job.emit({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
        job.emit({"type": "done", "rc": 1, "seconds": round(time.time() - job.started, 2),
                  "success": False, "job": job.id})
        job.finish(1)


def _run_and_release(job):
    try:
        run_job(job)
    finally:
        RUN_SLOT.release()


def _stage(out):
    for child in sorted(Path(out).glob(".archaeology-bundle-*")):
        if child.is_dir() and (child / "report.json").is_file():
            return child
    return None


def bundle_payload(job):
    out = job.dir / "out"
    # A bundle is only ready once the atomic commit marker and every member exist;
    # a run killed midway must not turn GET /api/report into a traceback.
    marker = out / "evidence.commit"
    if not marker.is_file():
        return {"ready": False}
    try:
        metadata = json.loads(marker.read_bytes())
        stage_name = metadata.get("stage") if isinstance(metadata, dict) else None
        if (not isinstance(stage_name, str) or not stage_name.startswith(".archaeology-bundle-")
                or "/" in stage_name or "\\" in stage_name):
            return {"ready": False}
        stage = out / stage_name
        if not all((stage / name).is_file() for name in ("report.json", "receipt.json", "commit.json")):
            return {"ready": False}
        if (stage / "commit.json").read_bytes() != marker.read_bytes():
            return {"ready": False}
        return _bundle_payload(job, out, stage)
    except (OSError, ValueError, TypeError):
        return {"ready": False}


def _bundle_payload(job, out, stage):
    report_bytes = (stage / "report.json").read_bytes()
    payload = {
        "ready": True,
        "report": json.loads(report_bytes),
        "receipt": json.loads((stage / "receipt.json").read_bytes()),
        "commit": json.loads((stage / "commit.json").read_bytes()),
        "workflow": json.loads((out / "workflow.json").read_text()) if (out / "workflow.json").is_file() else None,
        "stage": stage.name,
        "digests": {
            "report": _sha256(stage / "report.json"),
            "receipt": _sha256(stage / "receipt.json"),
            "commit": _sha256(stage / "commit.json"),
            "marker": _sha256(out / "evidence.commit") if (out / "evidence.commit").is_file() else None,
        },
        "exhibit": (out / "exhibit.html").is_file(),
    }
    return payload


FORGE_SCRIPT = r"""
import glob, hashlib, json, os, sys
tools, repo, src_out, work = sys.argv[1:5]
sys.path.insert(0, tools)
from execution_receipt import verify_persisted_receipt
from recoverable_run import verify_bundle
forge = os.path.join(work, "forged-out")
import shutil
shutil.copytree(src_out, forge)
stage = [d for d in glob.glob(os.path.join(forge, ".archaeology-bundle-*")) if os.path.isdir(d)][0]
rp, rc, cp = (os.path.join(stage, n) for n in ("report.json", "receipt.json", "commit.json"))
marker_path = os.path.join(forge, "evidence.commit")
report = json.load(open(rp, encoding="utf-8"))
flipped = []
def enc(o):
    return (json.dumps(o, indent=2, sort_keys=True) + "\n").encode("utf-8")
for branch in report.get("branches", []):
    if branch.get("recovery_review_gate") == "MANUAL_REVIEW_OF_UNMERGED_HISTORY":
        branch["recovery_review_gate"] = "NO_RECOVERY_REQUIRED_BY_ANCESTRY"
        flipped.append(branch.get("branch"))
report_bytes = enc(report)
receipt = json.load(open(rc, encoding="utf-8"))
receipt["sha256"] = hashlib.sha256(report_bytes).hexdigest()
receipt_bytes = enc(receipt)
marker = json.load(open(cp, encoding="utf-8"))
marker["report_sha256"] = receipt["sha256"]
marker["files"] = {"report.json": hashlib.sha256(report_bytes).hexdigest(),
                   "receipt.json": hashlib.sha256(receipt_bytes).hexdigest()}
marker_bytes = enc(marker)
open(rp, "wb").write(report_bytes); open(rc, "wb").write(receipt_bytes)
open(cp, "wb").write(marker_bytes); open(marker_path, "wb").write(marker_bytes)
result = {"flipped": flipped, "report_sha256": receipt["sha256"]}
try:
    verify_persisted_receipt(repo, report_bytes, receipt)
    result["chain_self_consistent"] = True
except Exception as exc:
    result["chain_self_consistent"] = False
    result["chain_error"] = f"{type(exc).__name__}: {exc}"
try:
    verify_bundle(repo, os.path.join(forge, "evidence"))
    result["rederived_ok"] = True
except Exception as exc:
    result["rederived_ok"] = False
    result["rederived_error"] = f"{type(exc).__name__}: {exc}"
print(json.dumps(result))
"""


def _run_forge(job):
    out = job.dir / "out"
    stage = _stage(out)
    if stage is None:
        return {"ok": False, "error": "no committed bundle yet"}
    work = Path(tempfile.mkdtemp(prefix="judge-forge-"))
    t0 = time.time()
    try:
        try:
            r = winhide.run(
                [sys.executable, "-c", FORGE_SCRIPT, str(TOOLS), str(job.repo_path()), str(out), str(work)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=(600 if job.local else 240), env=_child_env(),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "forge timed out"}
        if r.returncode != 0:
            return {"ok": False, "error": (r.stderr or r.stdout)[-500:]}
        lines = (r.stdout or "").strip().splitlines()
        result = json.loads(lines[-1]) if lines else {}
        if not isinstance(result, dict):
            return {"ok": False, "error": "forge produced an unexpected result"}
        if not result.get("flipped"):
            verdict = "INCONCLUSIVE"
        else:
            verdict = "REJECTED" if not result.get("rederived_ok") else "ACCEPTED"
        result.update({"ok": True, "seconds": round(time.time() - t0, 2), "verdict": verdict})
        return result
    except (ValueError, IndexError, KeyError):
        return {"ok": False, "error": "forge produced unreadable output"}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _run_restore(job):
    """Run the official restoration architect on this job's verified bundle."""
    out = job.dir / "out"
    if _stage(out) is None:
        return {"ok": False, "error": "no committed bundle yet"}
    dest = job.dir / "restoration"
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    t0 = time.time()
    try:
        r = winhide.run(
            [sys.executable, str(TOOLS / "restoration_architect.py"),
             "--repo", str(job.repo_path()), "--bundle", str(out / "evidence"),
             "--output", str(dest), "--timeout", str(600 if job.local else 120)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=(900 if job.local else 300), env=_child_env(),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "restoration timed out"}
    manifest_path = dest / "manifest.json"
    if r.returncode != 0 or not manifest_path.is_file():
        return {"ok": False, "rc": r.returncode, "error": (r.stderr or r.stdout or "").strip()[-800:]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {"ok": True, "rc": r.returncode, "seconds": round(time.time() - t0, 2),
            "manifest": manifest,
            "markdown": (dest / "RESTORATION.md").read_text(encoding="utf-8")}


def _run_patch(job, name):
    base = job.dir / "restoration" / "patches"
    if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._-]+[.]patch", name)):
        return None
    target = (base / name).resolve()
    if target.parent != base.resolve() or not target.is_file():
        return None
    return target.read_bytes()


def _run_verify(job):
    out = job.dir / "out"
    t0 = time.time()
    try:
        r = winhide.run(
            [sys.executable, str(TOOLS / "recoverable_run.py"), "--repo", str(job.repo_path()),
             "--bundle", str(out / "evidence"), "--verify"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=(300 if job.local else 120), env=_child_env(),
        )
        return {"ok": r.returncode == 0, "rc": r.returncode,
                "stdout": r.stdout.strip()[-600:], "stderr": r.stderr.strip()[-800:],
                "seconds": round(time.time() - t0, 2)}
    except subprocess.TimeoutExpired:
        return {"ok": False, "rc": None, "stdout": "", "stderr": "verification timed out", "seconds": round(time.time() - t0, 2)}


LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


def _authority_ok(authority, server_port):
    """Accept Host/Origin authorities for this loopback port, with or without a
    default port (browsers omit :80), rejecting anything else."""
    raw = (authority or "").strip().lower()
    if not raw or "/" in raw or "@" in raw or "?" in raw or "#" in raw:
        return False
    try:
        parts = urlsplit("//" + raw)
        hostname = parts.hostname
        port = parts.port
    except ValueError:
        return False
    if hostname not in LOOPBACK_HOSTS:
        return False
    if port is None:
        return server_port == 80
    return port == server_port


class Handler(BaseHTTPRequestHandler):
    server_version = "JudgeConsole/1.0"
    timeout = 15  # seconds a stalled client may hold a worker thread

    def log_message(self, fmt, *args):
        pass

    def _send(self, status, body=b"", ctype="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                         "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, status=200):
        self._send(status, json.dumps(obj).encode("utf-8"))

    def _host_ok(self):
        return _authority_ok(self.headers.get("Host"), self.server.server_port)

    def _origin_ok(self):
        origin = (self.headers.get("Origin") or "").strip().lower()
        if origin:
            parts = urlsplit(origin)
            if parts.scheme != "http" or not _authority_ok(parts.netloc, self.server.server_port):
                return False
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        return site in ("", "same-origin", "none")

    def _body(self):
        if (self.headers.get("Transfer-Encoding") or "").strip():
            raise ValueError("chunked request bodies are not supported")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("invalid Content-Length")
        if length < 0:
            raise ValueError("invalid Content-Length")
        if length > 1000000:
            raise ValueError("request body too large")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValueError("request body is not valid UTF-8 JSON")

    def _job(self, qs):
        jid = (qs.get("id") or [""])[0]
        with JOBS_LOCK:
            return JOBS.get(jid)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"loopback host required", "text/plain")
        url = urlparse(self.path)
        path, qs = url.path, parse_qs(url.query)
        if path in ("/", "/index.html"):
            return self._asset("index.html", "text/html; charset=utf-8")
        if path == "/app.js":
            return self._asset("app.js", "application/javascript; charset=utf-8")
        if path == "/style.css":
            return self._asset("style.css", "text/css; charset=utf-8")
        if path == "/api/health":
            env = _child_env()
            return self._json({"ok": True, "candidate": str(CANDIDATE), "python": sys.version.split()[0],
                               "git": shutil.which("git", path=env.get("PATH", "")) or None})
        if path == "/api/events":
            return self._events(qs)
        if path == "/api/report":
            job = self._job(qs)
            if not job:
                return self._json({"ready": False}, 404)
            try:
                return self._json(bundle_payload(job))
            except (OSError, ValueError) as exc:
                return self._json({"ready": False, "error": str(exc)}, 409)
        if path == "/api/patch":
            job = self._job(qs)
            if not job:
                return self._send(404, b"unknown job", "text/plain")
            data = _run_patch(job, (qs.get("name") or [""])[0])
            if data is None:
                return self._send(404, b"patch not found", "text/plain")
            return self._send(200, data, "text/x-diff; charset=utf-8")
        if path == "/api/exhibit":
            job = self._job(qs)
            exhibit = job.dir / "out" / "exhibit.html" if job else None
            if not exhibit or not exhibit.is_file():
                return self._send(404, b"exhibit not ready", "text/plain")
            return self._send(200, exhibit.read_bytes(), "text/html; charset=utf-8")
        return self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if not self._host_ok():
            self.close_connection = True
            return self._send(403, b"loopback host required", "text/plain")
        if not self._origin_ok():
            self.close_connection = True
            return self._json({"ok": False, "error": "cross-origin request rejected"}, 403)
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype and ctype != "application/json":
            self.close_connection = True
            return self._json({"ok": False, "error": "Content-Type must be application/json"}, 415)
        url = urlparse(self.path)
        try:
            body = self._body()
        except (socket.timeout, TimeoutError):
            self.close_connection = True
            return self._json({"ok": False, "error": "request body timed out"}, 408)
        except ValueError as exc:
            self.close_connection = True
            return self._json({"ok": False, "error": str(exc)}, 400)
        if not isinstance(body, dict):
            return self._json({"ok": False, "error": "JSON object body required"}, 400)
        if url.path == "/api/run":
            repo_value = body.get("repo")
            if repo_value is not None and not isinstance(repo_value, str):
                return self._json({"ok": False, "error": "repo must be a string"}, 400)
            if not RUN_SLOT.acquire(blocking=False):
                return self._json({"ok": False, "error": "an analysis is already running; wait for it to finish"}, 429)
            try:
                repo_arg = (repo_value or "").strip()
                tmp = tempfile.mkdtemp(prefix="judge-console-")
                job = Job(tmp)
                job.started = time.time()
                if repo_arg:
                    try:
                        root, baseline, branches, head = _inspect_local_repo(repo_arg)
                    except Exception as exc:
                        shutil.rmtree(tmp, ignore_errors=True)
                        RUN_SLOT.release()
                        return self._json({"ok": False, "error": str(exc)}, 400)
                    # The console's own scratch directory must never live inside the source.
                    if job.dir.resolve() == root or root in job.dir.resolve().parents:
                        shutil.rmtree(tmp, ignore_errors=True)
                        RUN_SLOT.release()
                        return self._json({"ok": False, "error": "refusing: scratch directory lies inside the source repository"}, 400)
                    job.source = str(root)
                    job.local = True
                    job.baseline = baseline
                    job.branch_names = branches
                with JOBS_LOCK:
                    JOBS[job.id] = job
            except BaseException:
                RUN_SLOT.release()
                raise
            try:
                threading.Thread(target=_run_and_release, args=(job,), daemon=True).start()
            except BaseException:
                with JOBS_LOCK:
                    JOBS.pop(job.id, None)
                shutil.rmtree(job.dir, ignore_errors=True)
                RUN_SLOT.release()
                raise
            return self._json({"id": job.id})
        jid = body.get("id", "")
        if not isinstance(jid, str):
            return self._json({"ok": False, "error": "id must be a string"}, 400)
        with JOBS_LOCK:
            job = JOBS.get(jid)
        if not job:
            return self._json({"ok": False, "error": "unknown job"}, 404)
        if url.path in ("/api/verify", "/api/forge", "/api/restore"):
            if not job.op_lock.acquire(blocking=False):
                return self._json({"ok": False, "error": "another operation is still running for this job"}, 409)
            try:
                if url.path == "/api/verify":
                    return self._json(_run_verify(job))
                if url.path == "/api/forge":
                    return self._json(_run_forge(job))
                return self._json(_run_restore(job))
            finally:
                job.op_lock.release()
        return self._send(404, b"not found", "text/plain")

    def _asset(self, name, ctype):
        target = ASSETS / name
        if not target.is_file():
            return self._send(404, b"missing asset", "text/plain")
        return self._send(200, target.read_bytes(), ctype)

    def _events(self, qs):
        job = self._job(qs)
        if not job:
            return self._send(404, b"unknown job", "text/plain")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        index = 0
        try:
            while True:
                with job.cond:
                    while index >= len(job.events) and not job.done:
                        job.cond.wait(timeout=5)
                    batch = job.events[index:]
                    index = len(job.events)
                    done = job.done
                if not batch:
                    if done:
                        break
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    continue
                for event in batch:
                    self.wfile.write(b"data: " + json.dumps(event).encode("utf-8") + b"\n\n")
                self.wfile.flush()
                if done and index >= len(job.events):
                    break
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


def prune_stale_jobs(max_age_seconds=24 * 3600):
    """Remove old console scratch directories so repeated use cannot pile them up."""
    root = Path(tempfile.gettempdir())
    removed = 0
    cutoff = time.time() - max_age_seconds
    for entry in root.glob("judge-console-*"):
        try:
            if entry.is_dir() and entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


class _ConsoleServer(ThreadingHTTPServer):
    """Loopback server that refuses to share its port with a second listener."""
    allow_reuse_address = False
    allow_reuse_port = False

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def _port(value):
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("port must be an integer")
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 0 and 65535")
    return port


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1", help="loopback only: 127.0.0.1, localhost or ::1")
    parser.add_argument("--port", type=_port, default=8765)
    parser.add_argument("--open", action="store_true", help="open the console in the default browser")
    args = parser.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("judge console is loopback-only; refusing non-local host")
    assets = _assets_dir()
    if not assets.is_dir() or not (assets / "index.html").is_file():
        raise SystemExit(f"missing console assets: {assets}")
    removed = prune_stale_jobs()
    if removed:
        print(f"pruned {removed} stale console scratch director{'y' if removed == 1 else 'ies'}")
    server_class = type("_ConsoleServer", (_ConsoleServer,),
                        {"address_family": socket.AF_INET6 if ":" in args.host else socket.AF_INET})
    try:
        server = server_class((args.host, args.port), Handler)
    except OSError as exc:
        raise SystemExit(f"cannot bind {args.host}:{args.port}: {exc}")
    server.daemon_threads = True
    shown_host = f"[{args.host}]" if ":" in args.host else args.host
    url = f"http://{shown_host}:{server.server_port}/"
    print(f"Repository Archaeologist judge console: {url}")
    print("Read-only presentation layer. Loopback only. Ctrl+C to stop.")
    if args.open:
        import webbrowser
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
