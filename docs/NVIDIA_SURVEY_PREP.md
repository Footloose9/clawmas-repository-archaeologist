# NVIDIA OpenShell feedback survey preparation

**Status:** preparation only. Do not submit without human review.

## Project/use case

Repository Archaeologist is a read-only Git archaeology workflow. It examines synthetic repository histories, classifies ancestry and exact-content relationships, creates independently verifiable evidence, and renders an offline exhibit. It never automatically merges, deletes, prunes, resets, or rewrites the examined repository.

## How OpenShell was used

OpenClaw controlled a bounded task through an existing OpenShell sandbox. The task used a source-bound synthetic fixture, generated evidence, inspected the report, and ran independent verification. A separate metadata-only witness tested an allowed endpoint and an endpoint denied by OpenShell policy.

## What worked well

- The sandbox provided a clear execution boundary for the workload.
- The source-bound command and read-only fixture made the demonstration reproducible.
- Network policy logs distinguished an allowed metadata request from a denied path.
- The deterministic evidence bundle made model output independently checkable.

## Friction and limitations

- Native OpenShell tooling and gateway endpoints were not uniformly discoverable from Windows; the supported control path had to be identified without guessing.
- OpenClaw's `timeoutSeconds` contract differs from native OpenShell's `--timeout` flag.
- Evidence transfer to a Windows-mounted destination encountered timestamp-preservation limitations and required a non-overwriting staging path.
- The R213 native denial log was correlated to the same OpenShell SSH relay window, but the receipt still intentionally does not claim native execution or authority attestation; the final video must show a sanitized correlation.
- HTTP status alone is insufficient to establish supervisor enforcement.

## Privacy and security

No credentials were copied into the sandbox. The public fixture is synthetic. No policy was weakened or changed for the demonstration. The project does not claim universal filesystem isolation or protected authority based on a tool result alone.

## Requested improvements

- Make the supported native control endpoint and sandbox discovery path clearer across host environments.
- Provide a stable, privacy-safe correlation identifier linking an allowed task, a denied policy decision, and the terminal result.
- Make evidence download robust across mounted Windows filesystems without requiring timestamp workarounds.
- Preserve supervisor policy decisions in a documented, non-sensitive receipt format.

## Overall assessment

OpenShell is a strong fit for demonstrating constrained agent workflows, especially when policy decisions are observable and independently distinguishable from application errors. R213 demonstrated the allowed/denied metadata sequence with native time correlation. The remaining integration gap is a privacy-safe, receipt-level correlation format across the cloud agent, native sandbox, supervisor policy log, and final evidence bundle.
