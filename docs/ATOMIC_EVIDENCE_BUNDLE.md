# Atomic evidence bundle: publication and recovery contract

## Purpose

The Repository Archaeologist retains a deterministic census report and a receipt
that binds the report digest to the repository's branch refs, object-graph
boundary, and engine source fingerprints. A reader must not interpret a report
as qualified evidence merely because a file named report.json exists.

## Commit visibility protocol (R195)

The runner `tools/recoverable_run.py` writes report.json, receipt.json, and
commit.json in a newly allocated private staging directory named
`.archaeology-bundle-<random>` outside the examined repository.
Each file is created exclusively and fsynced. The complete staging directory is
fsynced on POSIX. The commit.json contains member SHA-256 hashes, the report
digest, schema, and stage directory identity. After context revalidation, the
runner creates a hard link from the staged commit.json to
`<bundle-name>.commit`. Link creation is an exclusive, atomic no-overwrite
visibility operation on supported local filesystems. Directory synchronization
is requested after marker creation on POSIX.

Only `<bundle-name>.commit` identifies a committed bundle. The public bundle
name is a logical identifier, not a physical directory: committed_bundle_path
resolves its stage name using the marker. Verifiers must not examine staging
directories as committed evidence without a matching marker.

### Example

```shell
python tools/recoverable_run.py --repo /path/to/repository --bundle /trusted/evidence/run-001
python tools/recoverable_run.py --repo /path/to/repository --bundle /trusted/evidence/run-001 --verify
```

On Windows use Windows-style paths. Evidence directory must already exist,
be writable, be outside the examined repository, and reside on one filesystem.

## Recovery matrix

| Point of interruption | Marker visible? | Qualification |
| --- | --- | --- |
| Before analysis | No | No committed evidence |
| After report staged | No | Unqualified stage preserved |
| After receipt staged | No | Unqualified stage preserved |
| After staged files verified and fsynced | No | Unqualified stage preserved |
| After marker becomes visible but caller loses response | Yes | Independently re-verify; never rerun or overwrite |
| Repository refs or graph boundaries change afterward | Yes | Retained historical evidence exists; live verification rejects stale state |
| Member or marker bytes are altered | Yes | Digest or schema validation rejects |

No data are automatically deleted, quarantined, deduplicated or overwritten.
An interrupted stage remains visible for forensic classification; do not
promote it to committed evidence without a qualifying marker.

## Security and durability boundaries

* Atomic visibility is not the same as a cross-file filesystem transaction.
  A single marker is the commit decision; report and receipt are staged earlier.
* POSIX fsync requests and successful hard-link creation are not a demonstrated
  power-loss durability guarantee for all Windows, WSL-mounted NTFS, overlayfs,
  or remote filesystems. No physical power-cut testing has been performed.
* An attacker with write access to the evidence directory can tamper with
  the marker and content, or potentially fabricate internally consistent
  evidence. This is not signed or independently authenticated provenance.
* Checks detect tested repository and engine changes at observation points,
  not every transient, concurrent, or hostile same-user race.
* The deterministic execution receipt explicitly sets
  native_execution_verified=false and authority_attested=false.
  Provider success, autonomous tool invocation, and signed authorization are
  not inferred from a deterministic census.
* OpenShell policy remains in force. The runner must not bypass confinement.

## Known next steps

Qualify failure injection at the marker-creation and parent-sync boundary,
strengthen native Windows filesystem identity handling, verify OpenClaw native
tool execution and timeout recovery, measure scale, and prepare a reproducible
contest demonstration with only public-safe synthetic fixtures.
