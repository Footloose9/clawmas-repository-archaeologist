# Offline evidence exhibit: judge-facing demonstration

## Purpose

Generate a readable, self-contained HTML exhibit from an **already committed** Repository Archaeologist evidence bundle. This is a deterministic, read-only display of a source-verified branch census, not a replacement for OpenClaw agent provenance or security proofs.

The exhibit shows branch ancestry classes, per-branch recovery gates, changed paths and SHA-256 values, commit counts, and the recorded report digest. It explicitly states that automatic merges/deletions are unauthorized and that autonomous execution/authority are not attested.

## Generate the four-branch illustrative case

Use an **empty, new directory** and keep the outputs outside the synthetic repository:

```text
python tools/generate_fixture.py --repo <new-output-parent>/source
python tools/recoverable_run.py --repo <new-output-parent>/source --bundle <new-output-parent>/evidence
python tools/render_evidence_brief.py --repo <new-output-parent>/source --bundle <new-output-parent>/evidence --out <new-output-parent>/exhibit.html
python tools/recoverable_run.py --repo <new-output-parent>/source --bundle <new-output-parent>/evidence --verify
```

The four branches intentionally distinguish unique new content, a same-path conflict, a different-path exact duplicate, and a separate alternative implementation. The generator refuses a populated destination. The exhibit renderer refuses an existing output file.

## Larger operational-shape demonstration

Run the existing `generate_operational_shape_fixture.py` in a new directory to create a synthetic 432-file baseline and three branches modeling one budget change, two budget changes, and phase-observability. This is a **synthetic abstraction** of observed categories, not copied third-party source or a reproduction of an entire private repository.

## Evidence model and limits

1. `render_evidence_brief.py` calls `verify_bundle` before reading a committed report. Verification checks the marker, report and receipt hashes, engine identity, repository identity, branch refs, and recorded checkpoint.
2. Filesystem marker visibility is not an independently attested claim of universal crash durability or adversarial authenticity.
3. The exhibit is offline HTML with no scripts, external fonts, dependencies, or network calls. It is an interpretation of the underlying evidence, which should remain available for independent verification.
4. Matching SHA-256 does not establish that different branches are interchangeable; matching content at moved paths does not prove rename intent.
5. No automated repository merges, deletions, Git ref updates, or protected operations are performed by the renderer.
6. R209 adds a cloud-controlled OpenClaw `exec`/`read` trace and completed response for an allowed run. The archaeology receipt still records `native_execution_verified=false` and `authority_attested=false`; the exhibit is not proof of protected authority or supervisor attestation.

## R204 independent acceptance

- Windows: `test_render_evidence_brief.py` 2/2 PASS, including rejection of a deliberately tampered report in a disposable synthetic fixture.
- Windows four-branch persisted exhibit: retained in private qualification custody; SHA-256 `2d4a4b517c1c6d8d38085050d9f7c9db2d487af80f051c12251836af4d9e4026`.
- Native OpenShell larger fixture exhibit: retained in private sandbox qualification custody; SHA-256 `9386f179effe20df4edaa6cd2a9aaa77ababf5af58e6496cd4d5bd3e68698028`. It was generated inside a restricted OpenShell sandbox and verified against a committed atomic bundle.
- The private real ACPX evidence remains unchanged and is **not** embedded in the public illustrative exhibit.

## Judge demonstration outline

Start with a synthetic repository whose identical filenames, shared hashes, and unique commits lead to different decisions. Run the archaeologist, show its committed evidence, open the offline exhibit, and expand the four branch decisions. Then show the 432-file operational-shape case inside OpenShell. Finally, show a deliberately tampered disposable report being rejected, and explain why no merge or deletion was authorized. Describe the R209 OpenClaw integration as a cloud-controlled, independently verified allowed run; do not describe the receipt as native-execution or authority attestation.
