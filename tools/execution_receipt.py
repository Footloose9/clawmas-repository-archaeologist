"""Evidence-bound recovery decisions; no provider or repository mutations."""
import hashlib
import json
from pathlib import Path
from archaeologist import git, graph_boundary, git_layout


def capture_refs(repo):
    repo = Path(repo).resolve(strict=True)
    raw = git(repo, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads")
    refs = {}
    for line in raw.decode("utf-8", "surrogateescape").splitlines():
        oid, name = line.split(" ", 1)
        refs[name.removeprefix("refs/heads/")] = oid
    return refs


def verify_live_checkpoint(repo, report_bytes, receipt):
    if not isinstance(receipt, dict):
        raise ValueError("Receipt must be a JSON object")
    expected_refs = receipt.get("refs")
    if not isinstance(expected_refs, dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in expected_refs.items()):
        raise ValueError("Receipt refs must map names to object ids")
    baseline = receipt.get("baseline")
    if not isinstance(baseline, str) or baseline not in expected_refs:
        raise ValueError("Receipt baseline is absent from its refs")
    expected_digest = receipt.get("sha256")
    if not isinstance(expected_digest, str) or len(expected_digest) != 64:
        raise ValueError("Receipt digest is missing or malformed")
    before = capture_refs(repo)
    if before != expected_refs:
        raise ValueError("Live repository reference mismatch")
    digest = checkpoint_identity(
        report_bytes, baseline, before[baseline],
        expected_refs=before, expected_digest=expected_digest)
    if capture_refs(repo) != before:
        raise ValueError("References changed during checkpoint verification")
    return digest


from report_output import write_report


def repository_identity(repo):
    root = Path(repo).resolve(strict=True)
    layout = git_layout(root)
    meta = Path(layout["git_metadata"])
    common = Path(layout["git_common_dir"])
    shallow_path = common / "shallow"
    shallow_bytes = shallow_path.read_bytes() if shallow_path.exists() else b""
    shallow_flag = git(root, "rev-parse", "--is-shallow-repository").strip().decode("ascii")
    if shallow_flag not in ("true", "false"):
        raise ValueError("Unexpected shallow state")
    stat = root.stat()
    return {
        "root": str(root),
        "filesystem_identity": [stat.st_dev, stat.st_ino],
        "git_metadata": str(meta),
        "git_metadata_identity": [meta.stat().st_dev, meta.stat().st_ino],
        "git_common_metadata": str(common),
        "git_common_metadata_identity": [common.stat().st_dev, common.stat().st_ino],
        "repository_layout": layout,
        "graph_boundary": graph_boundary(root),
        "object_format": git(root, "rev-parse", "--show-object-format").decode().strip(),
        "shallow": shallow_flag == "true",
        "shallow_boundary_sha256": hashlib.sha256(shallow_bytes).hexdigest(),
    }


def engine_identity():
    directory = Path(__file__).resolve().parent
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in ("archaeologist.py", "archaeologist_v2.py", "winhide.py",
                         "execution_receipt.py", "report_output.py", "recoverable_run.py")}


def capture_execution_context(repo):
    return {"repository_identity": repository_identity(repo),
            "refs": capture_refs(repo), "engine": engine_identity()}


def create_receipt(repo, report_bytes, baseline="main", native_execution=None,
                   execution_context=None):
    if native_execution is not None and not isinstance(native_execution, dict):
        raise TypeError("Native execution metadata must be a mapping")
    initial_identity = repository_identity(repo)
    refs_before = capture_refs(repo)
    current_context = {"repository_identity": initial_identity,
                       "refs": refs_before, "engine": engine_identity()}
    if execution_context is not None and execution_context != current_context:
        raise ValueError("Pre-execution context mismatch")
    report_hash = hashlib.sha256(report_bytes).hexdigest()
    if baseline not in refs_before:
        raise ValueError("Missing baseline")
    checkpoint_identity(report_bytes, baseline, refs_before[baseline],
                        expected_refs=refs_before, expected_digest=report_hash)
    if repository_identity(repo) != initial_identity or capture_refs(repo) != refs_before:
        raise ValueError("Repository changed while producing receipt")
    return {
        "schema": "clawmas.archaeologist.execution-receipt.v1",
        "repository_identity": initial_identity,
        "refs": refs_before,
        "baseline": baseline,
        "sha256": report_hash,
        "engine": current_context["engine"],
        "pre_execution_context_matched": execution_context is not None,
        "native_execution": native_execution,
        "native_execution_verified": False,
        "authority_attested": False,
    }


def publish_receipt(repo, destination, receipt):
    payload = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    write_report(repo, destination, payload)


def verify_persisted_receipt(repo, report_bytes, receipt):
    if not isinstance(receipt, dict):
        raise ValueError("Receipt must be a JSON object")
    if receipt.get("schema") != "clawmas.archaeologist.execution-receipt.v1":
        raise ValueError("Unsupported receipt schema")
    # The local engine cannot attest native execution or external authority;
    # a receipt claiming otherwise is inconsistent with how receipts are made.
    if receipt.get("native_execution_verified") is not False:
        raise ValueError("Receipt claims unattestable native execution")
    if receipt.get("authority_attested") is not False:
        raise ValueError("Receipt claims unattestable authority")
    if receipt.get("native_execution") is not None and not isinstance(receipt.get("native_execution"), dict):
        raise ValueError("Receipt native_execution is malformed")
    identity_before = repository_identity(repo)
    if receipt.get("repository_identity") != identity_before:
        raise ValueError("Repository identity or ancestry boundary mismatch")
    if receipt.get("engine") != engine_identity():
        raise ValueError("Archaeology engine changed")
    digest = verify_live_checkpoint(repo, report_bytes, receipt)
    if repository_identity(repo) != identity_before:
        raise ValueError("Repository changed during receipt verification")
    return digest

def checkpoint_identity(report_bytes, expected_baseline, expected_head, *,
                        expected_refs, expected_digest):
    try:
        report = json.loads(report_bytes)
    except (TypeError, ValueError):
        raise ValueError("Checkpoint report is not valid JSON")
    if not isinstance(report, dict):
        raise ValueError("Checkpoint report must be a JSON object")
    if report.get("schema") != "clawmas.archaeologist.census.v2":
        raise ValueError("Unsupported checkpoint schema")
    if report.get("baseline_branch") != expected_baseline:
        raise ValueError("Checkpoint baseline mismatch")
    if report.get("baseline_head") != expected_head:
        raise ValueError("Checkpoint head mismatch")
    branches = report.get("branches")
    if not isinstance(branches, list):
        raise ValueError("Checkpoint branches must be a list")
    if report.get("branch_count_excluding_baseline") != len(branches):
        raise ValueError("Checkpoint branch count mismatch")
    if any(not isinstance(b, dict) or b.get("auto_merge_authorized") is not False or
           b.get("auto_delete_authorized") is not False for b in branches):
        raise ValueError("Checkpoint contains unsupported authority")
    refs = {expected_baseline: expected_head}
    for branch in branches:
        name = branch.get("branch")
        head = branch.get("head")
        if not isinstance(name, str) or not name or not isinstance(head, str) or not head:
            raise ValueError("Checkpoint branch entry is malformed")
        if name in refs:
            raise ValueError("Duplicate checkpoint branch")
        refs[name] = head
    if refs != expected_refs:
        raise ValueError("Checkpoint reference mismatch")
    digest = hashlib.sha256(report_bytes).hexdigest()
    if digest != expected_digest:
        raise ValueError("Checkpoint digest mismatch")
    return digest


def recovery_decision(*, provider_status, checkpoint_verified,
                      autonomous_tool_verified, attempts, retry_budget):
    if type(checkpoint_verified) is not bool or type(autonomous_tool_verified) is not bool:
        raise ValueError("Verification flags must be booleans")
    if type(attempts) is not int or type(retry_budget) is not int:
        raise ValueError("Attempt counts must be integers")
    if attempts < 0 or retry_budget < 0:
        raise ValueError("Attempt counts must be nonnegative")
    if provider_status not in ("success", "idle_timeout", "error"):
        raise ValueError("Unknown provider status")
    if provider_status == "success" and checkpoint_verified and autonomous_tool_verified:
        return "AUTONOMOUS_SUCCESS"
    if provider_status == "idle_timeout" and attempts < retry_budget:
        return "RESUME_VERIFIED_CHECKPOINT" if checkpoint_verified else "RETRY_AGENT"
    if checkpoint_verified:
        return "DEGRADED_DETERMINISTIC_EVIDENCE"
    return "FAILED_UNQUALIFIED"
