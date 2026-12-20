# Linked worktrees: committed-history archaeology

The repository archaeologist supports both conventional .git/ checkouts and linked Git worktrees whose .git control file points into the shared repository's worktrees/ metadata. The read-only engine checks:

- requested root equals Git's reported checkout root;
- .git is an ordinary directory or control file, not a symlink;
- Git's absolute metadata and common directories resolve;
- linked control file, shared commondir and per-worktree backlink agree;
- only non-bare checkouts qualify;
- graph-boundary, graft and shallow-history checks use common metadata;
- reports identify the worktree layout and explicitly exclude uncommitted content;
- receipts bind individual worktree and shared metadata identities.

A linked workspace and a common repository may share Git objects and branch references without being identical execution or working-tree environments. A matching commit or blob does not prove interchangeable intent.

## Observed operational motivation (private evidence, not reproduced here)

Real development experiments retained four file trees whose worktree registrations had gone stale. Three variants differed from their reference in only one or two examined source files, yet those edits affected timeout budgets or phase instrumentation. Both the research files and stale registrations were preserved. No git worktree prune was used.

This public-safe description omits proprietary source paths and contents. It identifies an evidence class, not proof that every stale worktree is recoverable.

## Qualification boundary

Tests construct disposable linked worktree fixtures, distinguish committed history from uncommitted files, compare branch and blob identity, and reject contradictory worktree backlinks and cross-worktree receipt replay. No branch merge, delete, checkout, ref update, worktree prune or signing is authorized by the archaeology engine.

Missing metadata, same-user races, unreachable or partial Git objects, Windows portable pathname ambiguities, stale worktree resurrection and worktree-local index state are not qualified for autonomous repair. Unverified cases must fail closed.
