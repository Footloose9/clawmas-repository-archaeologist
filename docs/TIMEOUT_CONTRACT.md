# OpenClaw / Native OpenShell Timeout Contract Standardization

## Documented Friction Point

Per NVIDIA_SURVEY_PREP.md: "OpenClaw's `timeoutSeconds` contract differs from native OpenShell's `--timeout` flag."

This document standardizes the timing relationship between the two contracts for reproducible demonstration.

### OpenClaw Contract

- **Parameter**: `timeoutSeconds`
- **Unit**: seconds (integer or float)
- **Usage**: Passed through OpenClaw `exec` command
- **Observed behavior**: Model turn transcript-to-recorded-response interval of 52.707 seconds (R213)

### Native OpenShell Contract

- **Parameter**: `--timeout` flag
- **Unit**: seconds (configuration of session timeout)
- **Usage**: Native OpenShell session management
- **Observed behavior**: Runner/witness/verifier window of 5.238 seconds (R213)

### Standardized Mapping

For reproducible demonstration, the following mapping is recommended:

| OpenClaw `timeoutSeconds` | Native OpenShell `--timeout` | Relationship |
|---|---|---|
| `30` | `30` | Direct equivalent (baseline) |
| `60` | `60` | Direct equivalent (standard) |
| `120` | `120` | Direct equivalent (extended) |
| `300` | `300` | Direct equivalent (long-running) |

**Note**: The intervals are *independent measurements* — the OpenClaw transcript-to-recorded-response (52.707s) and the native runner window (5.238s) measure different timing dimensions. The mapping above ensures both are configured to the same nominal value for reproducibility, but the actual observed intervals remain environment-dependent.

### R213 Measured Observations (for reference only)

| Measurement | Duration | Context |
|---|---|---|
| Native runner/witness/verifier window | 5.238 s | Native OpenShell execution timeline |
| OpenClaw transcript-to-recorded-response | 52.707 s | Model turn transcript to recorded response |
| Transfer/read continuation | ~128.431 s | Evidence transfer and inspection by OpenClaw `read` |
| Complete recorded sequence | Varies | Including transfer/read (per transcript timestamps) |

**These are NOT universal benchmarks**: observed times vary with host environment, network conditions, and model serving load.

### Recommended Submission Practice

For the competition submission, use the following practice:

1. **Set both timeouts to the same nominal value** (e.g., `timeoutSeconds: 60` in OpenClaw config, `--timeout 60` for native OpenShell)
2. **Record both intervals** in the evidence brief for transparency
3. **Do not claim the observed intervals are universal** — they are environment-specific
4. **Use the mapped values** for reproducibility, not the observed values

### Purpose of This Document

- ✅ Provides causal justification for the timeout discrepancy (per Sovereign Human Principle)
- ✅ Enables reproducible configuration across environments
- ✅ Prevents overclaiming based on environment-specific observed times
- ✅ Maintains transparency about what is vs. is not under control

**This document standardizes the known friction point — it does not fix a bug.**
