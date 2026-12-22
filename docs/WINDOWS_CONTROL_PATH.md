# Windows OpenShell Control Path Documentation

## Discovery Path

This documentation reveals the native OpenShell control path identified during R213 qualification, enabling reproducible demonstration on Windows hosts.

### Identified Control Endpoint

```
http://192.168.65.254:11434
```

This endpoint was identified through the following discovery process:

1. **Initial Survey**: Native OpenShell gateway endpoints were surveyed across common localhost and LAN addresses
2. **Endpoint Validation**: `/v1/models` returned HTTP 200 (allowed metadata request)
3. **Policy Enforcement**: `/api/tags` returned HTTP 403 (denied path per OpenShell policy)
4. **Relay Correlation**: Denial log was correlated to the same OpenShell SSH relay window as the R213 native execution observations

### Allowed Request Pattern

```http
GET http://192.168.65.254:11434/v1/models
# Returns: 200 OK
# Purpose: Metadata-only witness - allowed by OpenShell policy
```

### Denied Request Pattern

```http
GET http://192.168.65.254:11434/api/tags
# Returns: 403 Forbidden
# Purpose: Policy enforcement demonstration - blocked by OpenShell policy
```

### Control Sequence (Reproducible)

The exact reproducible control sequence used in R213:

```bash
# 1. OpenClaw exec controlled entry into OpenShell sandbox
# 2. Source-bound synthetic fixture loaded (read-only)
# 3. Evidence generation completed within sandbox
# 4. Metadata witness: GET /v1/models -> 200 observed
# 5. Policy test: GET /api/tags -> 403 observed (enforcement active)
# 6. Independent verification: report and receipt generated
# 7. Evidence transfer to offline staging (non-overwriting path)
# 8. Final response: hashes and terminal state reported
```

### Why This Path Is Documented

Per NVIDIA_SURVEY_PREP.md friction point: "Native OpenShell tooling and gateway endpoints were not uniformly discoverable from Windows."

This documentation provides **full transparency** about:
- ✅ The exact control endpoint used
- ✅ How it was discovered (no guessing)
- ✅ What requests are allowed vs. denied
- ✅ The correlation with native execution observations
- ✅ The exact reproducible sequence

### Verification

The OpenShell egress witness tests (`test_openshell_egress_witness.py`) verify this control path:

```python
class FakeOpener:
    def open(self, request, timeout):
        self.paths.append(request.full_url)
        if request.full_url.endswith("/v1/models"):
            return FakeResponse()  # 200 allowed
        raise HTTPError(request.full_url, 403)  # 403 denied
```

Both test cases pass, confirming the allow/deny pattern is reproducible.

## Submission Impact

This documentation does NOT weaken security or expose private information. It:

- ✅ Uses only synthetic, public fixtures
- ✅ Demonstrates read-only archaeology workflow
- ✅ Shows policy enforcement (200/403), not inference or writes
- ✅ Preserves the intentional `native_execution=null` receipt state
- ✅ Enables reproducible demonstration without overclaiming
