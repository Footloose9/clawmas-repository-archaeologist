# Open-Source Conformance Declaration

Status: working repository declaration; not a qualification of an agent, sandbox, or competition submission.

This repository adopts the [Open Source Conformance Standard](https://github.com/Footloose9/agent-conformance-lab/blob/main/docs/OPEN_SOURCE_CONFORMANCE_STANDARD.md) for read-only Git archaeology, evidence-grade fingerprints, and branch-history analysis.

## Repository identity and scope

Clawmas Repository Archaeologist is an independent public implementation for inspecting Git history and producing evidence about file identity, ancestry, and branch relationships. It is not part of the private Root or Project Brain, and it does not authorize changes to an examined repository.

The repository itself does not constitute:

- a qualified OpenClaw or OpenShell tool;
- a security boundary for an external agent;
- a deletion, merge, rewrite, or cleanup authority;
- proof that a discovered contribution is original in the broader world;
- proof that a same-name file is the same artifact;
- proof that an exact duplicate should be removed.

## Read-only behavior contract

The baseline tool must:

- invoke only declared read-only Git operations against the examined repository;
- avoid executing repository content;
- avoid modifying the examined Git worktree, index, refs, objects, or configuration;
- keep any report output separately authorized from the examined repository;
- preserve the examined baseline, source revision, and command result;
- report blocked, failed, incomplete, and unavailable operations rather than silently substituting results.

Any future write-capable integration requires a separate explicit contract, authorization boundary, and review. It must not be inferred from the baseline tool.

## Evidence and classification boundary

A result may identify:

- file paths and Git object IDs;
- per-file content hashes;
- ancestry and branch reachability;
- exact duplicate content under different names;
- same-name files with different content;
- parallel or independent implementations under the examined history;
- uncertainty caused by shallow, incomplete, rewritten, or unavailable history.

These observations do not by themselves establish authorship, intent, legal ownership, maliciousness, or a reason to delete or merge anything.

Every report should distinguish:

- **Observed:** directly returned by a declared Git command;
- **Derived:** calculated from observed IDs, hashes, or ancestry;
- **Inferred:** a bounded interpretation of the observed structure;
- **Hypothesized:** a possible explanation requiring further evidence;
- **Unknown:** not established because history or source is incomplete;
- **Contradicted:** inconsistent with a later verified observation.

## Reproducibility

A report should record:

```text
report_id
examined_repository_identity
examined_revision
baseline_revision
tool_revision
commands
platform
resource_limits
observed_results
derived_results
limitations
review_status
```

The synthetic fixture generator and test suite are evidence about the declared fixture and implementation. They are not evidence that every arbitrary repository, agent environment, or OpenShell policy behaves identically.

Shallow histories, linked worktrees, concurrent filesystem changes, unusual Git object stores, and inaccessible refs must be detected or reported as limitations where relevant.

## Agnostic integration boundary

The archaeologist may later be invoked by OpenClaw, OpenShell, another agent framework, a local process, or a human. Those are replaceable execution adapters. The archaeology semantics remain independent of any model, agent, protocol, shell, operating system, cloud, or orchestration product.

An integration must declare:

- adapter and tool revision;
- input repository and baseline contract;
- filesystem and network permissions;
- whether output is returned, persisted, or both;
- failure, refusal, timeout, cancellation, and partial-result states;
- whether the examined repository remains unchanged.

No adapter may convert an observation into an authority decision.

## Security and privacy

The public project must not publish credentials, private repository content, wallet material, or unnecessary personal data. Reports should use the minimum path, identity, and history information needed for the stated research purpose.

Security issues should follow [SECURITY.md](../SECURITY.md). Any unauthorized write attempt, content execution attempt, or policy bypass observed during qualification must be preserved as evidence and reported separately from successful read-only behavior.

## Contribution and review path

Contributors should identify whether a change concerns Git command selection, fingerprinting, ancestry analysis, fixture generation, report serialization, an execution adapter, or documentation. Claims about safety or qualification require an exact commit, reproduction procedure, expected result, and observed result.

The project remains independent until an external integration is demonstrably accepted through its own review process.

## Current limitations

This declaration does not establish:

- qualification under OpenClaw or OpenShell;
- protection against every possible Git or filesystem edge case;
- correctness for shallow or concurrently changing repositories unless explicitly tested;
- authorship, legal ownership, malicious intent, or deletion authority;
- safety of an unreviewed agent adapter.

The exact reviewed commit controls. Subsequent changes require renewed review.
