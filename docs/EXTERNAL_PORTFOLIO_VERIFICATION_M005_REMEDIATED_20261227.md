# External M005 Replay-Safety Remediation Observation — 2026-12-27

Status: **OBSERVED_PASS**

RaRa externally executed the complete portfolio verification suite against Agent commit `a5f26e4d28b891a402a71d8ecf7d973a113dc670`, the post-remediation commit for the M005 replay-safety defect.

- Workflow: [External portfolio evidence verifier](https://github.com/Footloose9/clawmas-repository-archaeologist/actions/runs/52110514159)
- Job: `external-verifier` (`161132193084`)
- Verifier commit: `a910148c012b384d0e8cc934ee6191975c0be96c`
- Receipt artifact: `external-portfolio-verification-receipt`
- Artifact digest: `sha256:219f2374fe16e6c31130051bc3fc517e1444692b220befa5c1ce8de69721c233`
- Artifact expiry: 2027-01-10

The receipt reports successful execution of M001–M006 with no unsupported mutations. M005 used observer revision 2.0 against the real `Inbox`/`drain` path:

- effect count: 1
- duplicate effect count: 0
- pending after lost reply: 0
- pending after retry: 0
- unknown hold after lost reply: 1
- unknown hold after retry: 1
- result: `REPLAY_SAFETY_GUARD_CONFIRMED`

The guard establishes at-most-once behavior when the delivery acknowledgement is ambiguous. It does not claim that the held delivery completed; explicit reconciliation remains required. The original pre-remediation M005 contradiction is preserved as a separate durable observation.
