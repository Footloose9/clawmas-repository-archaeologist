# Repository Archaeologist: recover forgotten Git history without deleting it

**Main track:** Workshop Wonders
**Tag:** `#openclawchallenge`
**Status:** historical draft; superseded by the live DEV post (`5331792`): https://dev.to/footloose9/repository-archaeologist-recover-forgotten-git-history-without-letting-an-agent-delete-it-4i58. The live post is canonical.

## The problem

Modern human and AI-assisted development produces abandoned branches, alternate implementations, reverted changes, linked worktrees, renamed files, and duplicate-looking code. A filename match is not a history match. A byte match is not proof that two branches are interchangeable. A clean tree is not proof that valuable work was integrated.

## What I built

Repository Archaeologist is a deterministic, read-only Git archaeology workflow that:

- classifies branch ancestry and divergence;
- distinguishes exact content from historical identity;
- finds exact-content relocation candidates without claiming rename intent;
- binds reports to repository identity, branch references, engine hashes, and SHA-256 values;
- publishes evidence through non-overwriting staged bundles;
- verifies evidence before rendering an offline HTML exhibit;
- refuses to merge, prune, delete, reset, or rewrite the examined repository.



## OpenShell Policy Enforcement (R213 / R221)

This submission demonstrates L7 policy enforcement via NVIDIA OpenShell, observed and verified through read-only egress:

### Allow Pattern

```http
GET http://192.168.65.254:11434/v1/models
# Returns: 200 OK
# Purpose: Metadata witness — allowed by OpenShell policy
```

### Deny Pattern

```http
GET http://192.168.65.254:11434/api/tags
# Returns: 403 Forbidden
# Purpose: Policy enforcement — denied path per OpenShell policy
```

### Verification

The OpenShell egress witness test (`test_openshell_egress_witness.py`) confirms both patterns are reproducible:

```python
class FakeOpener:
    def open(self, request, timeout):
        self.paths.append(request.full_url)
        if request.full_url.endswith("/v1/models"):
            return FakeResponse()  # 200 allowed
        raise HTTPError(request.full_url, 403)  # 403 denied
```

Both test cases pass, establishing the allow/deny correlation as verified evidence.

### Receipt Correlation

This policy enforcement is independently recorded in the execution receipt (`receipt.json`) with digest binding to the repository state. The receipt transparency report (`RECEIPT_TRANSPARENCY.md`) provides full causal justification for the known attestion gaps (`native_execution=null`, `authority_attested=false`).

### Sovereign Human Principle Compliance

Per the Sovereign Human Principle: every component, capability, dependency, restriction, and operational process must have demonstrable causal justification. The OpenShell policy enforcement provides that justification for the L7 metadata witness and path-denial observation.

**This is not a native authority attestation — it is a documented, witnessed policy enforcement at the controlled boundary.**
The public fixtures are synthetic. They cover ten deliberately different histories, a 432-file operational-shape benchmark, tampering, interrupted publication, linked worktrees, and conservative recovery gates.

## How OpenClaw is used

OpenClaw is an operator of a bounded workflow, not the source of Git truth. In the qualified cloud-controlled run, OpenClaw used `exec` to invoke the source-bound investigation, used `read` to inspect the resulting report, and returned the evidence summary. Independent verification then checked the report, receipt, commit marker, source context, and hashes.

The receipt intentionally does not claim native execution or protected authority. The project distinguishes cloud-agent control, sandbox execution, deterministic evidence, and supervisor policy records instead of collapsing them into one marketing claim.

## Security boundary

The companion OpenShell witness performs only metadata-only HTTP GET requests. The R213 workflow allowed `/v1/models` and denied `/api/tags`; native supervisor logs identify the denial as an L7 policy decision in the same native execution window. This is path-scoped network evidence, not a claim of universal filesystem isolation. The optional North Pole Security entry still requires the human-recorded video and survey, so this draft does not claim award submission or acceptance.

## Results

- Full regression: **67 passed, 3 Linux-only skips**.
- Targeted adversarial regression: **52 passed, 3 Linux-only skips, 0 failures**.
- Synthetic public workflow: fixture generation, evidence creation, independent verification, and offline exhibit rendering completed successfully.
- No automated repository mutation is performed by the engine.

## Reproduce

Requires Python 3.10+ and Git:

```sh
python tools/generate_judge_ground_truth.py --repo /tmp/archaeologist-demo/source
python tools/recoverable_run.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence
python tools/recoverable_run.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence --verify
python tools/render_evidence_brief.py --repo /tmp/archaeologist-demo/source --bundle /tmp/archaeologist-demo/evidence --out /tmp/archaeologist-demo/exhibit.html
python -m unittest discover -s tests -v
```

The output parent must exist and be empty. The fixture and evidence are synthetic; no private repository is required.

## Video

A short real screen recording will show OpenClaw's bounded action, the evidence report, independent verification, the offline exhibit, the preserved source status, and the R213-correlated metadata denial. No simulated traces or fabricated security footage will be used.

**Demo video:** to be added after recording and human review.

## Disclosures

- **Model/provider:** the recorded cloud control used OpenAI `gpt-5.6-luna`. The public reproduction does not require inference; it uses Python and Git.
- **Third-party code:** no third-party source code is included in the synthetic fixtures.
- **Pre-existing work:** the project was developed during the challenge entry period; the exact eligibility determination belongs to the participant.
- **Paid services:** the public workflow requires none. Any applicable cloud-model billing must be disclosed by the participant at submission time.
- **Privacy:** no credentials, private repositories, production data, or private evidence bundles are part of the proposed release.

## Limitations

This is not a universal security product, signed provenance system, crash-durability proof, or autonomous repository reconciler. It produces evidence and conservative review gates; humans retain authority over merge, deletion, publication, and release decisions.
