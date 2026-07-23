# Security Report

## Threat model and validation scope

The review covered untrusted HTTP and file input, credentials and role checks,
object-level job access, registry mutation, filesystem paths, subprocess
boundaries, model artifacts, Docker and CI configuration, dependency manifests,
and release evidence. This was a parent-agent static and test-driven review;
no delegated worker was available, so it is not an independent exhaustive
security certification.

## Confirmed and fixed

| ID | Category | Severity | Confidence | Affected location | Reachable entry point | Resolution and test |
| --- | --- | --- | --- | --- | --- | --- |
| SEC-001 | Dependency supply chain | High | High | `requirements.txt:60,122` | Documented full local installation | `GitPython==3.1.50` and `pyasn1==0.6.3` were vulnerable while CI resolved newer dependencies. Pinned patched releases in `68ffff1`; `test_documented_full_install_uses_patched_pip_audit_dependencies` prevents regression. |
| SEC-002 | Request-body DoS | Medium | High | legacy size middleware in `src/modelops/serving/app.py` | Chunked `/v1` JSON request | Replaced declared-header-only validation with stream-aware ASGI enforcement in `bc0af2e`; `tests/unit/test_request_size.py` proves rejection, audit event generation, and legacy-route boundary. |

`pip-audit -r requirements.txt --ignore-vuln CVE-2025-69872` now completed with
no known non-ignored vulnerabilities. `CVE-2025-69872` remains the sole
version-controlled exception and was not broadened.

## Suppressed false positives

- `httpx2` was inspected because its name resembles a package shadow. The
  deployed Starlette dependency explicitly imports it and its publisher metadata
  identifies it as the maintained Pydantic HTTPX continuation; no exploit or
  unsupported import path was demonstrated.
- Local Docker and Trivy execution was unavailable because Docker Desktop was
  not running. Successful CI run `29831279128` artifacts reported zero
  HIGH/CRITICAL findings for filesystem, API image, MLflow image, staging API
  image, and staging configuration scans.

## Deferred and residual risk

Legacy unversioned routes remain intentionally unauthenticated for backward
compatibility. In-process controls are not distributed across replicas. Model
artifact provenance, external DAST, remote staging validation, centralized
audit retention, and managed secret rotation require external infrastructure.
