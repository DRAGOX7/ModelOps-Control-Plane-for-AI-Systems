# Infrastructure Threat Model

This document covers the Phase 82 single-VM staging package. It is a focused
engineering threat model, not a security certification or independent audit.

| Threat | Asset and trust boundary | Attack path | Existing and Phase 82 controls | Residual risk and evidence |
|---|---|---|---|---|
| Leaked environment file | Credentials outside the host trust boundary | Read or archive `.env.staging` | Secrets moved to explicit files; `.env` ignored; diagnostics exclude them | Host compromise still exposes mounted files; `validate-secrets.sh` and Git checks |
| Committed credentials | Repository and CI artifact boundary | Placeholder mistaken for a real key | Gitleaks, placeholder-only examples, no direct staging secret values | False negatives or history leaks require rotation and history review |
| Container escape | Host kernel boundary | Root, capabilities, or writable filesystem | Non-root API image, `cap_drop: ALL`, no-new-privileges, read-only compatible services, PID limits | Docker/kernel vulnerabilities remain; Compose static validator |
| Public internal service | Edge boundary | Host connects to database, MinIO, or observability port | Only proxy publishes ports; four segmented networks | Host and Docker operator remain trusted; Compose network isolation is not a firewall |
| Excessive database privilege | API to PostgreSQL boundary | API credential uses bootstrap/superuser role | Separate app, MLflow, migration, and backup roles; API uses `modelops_app` | Shared MLflow database still needs schema review; init SQL and privilege checks |
| Excessive object-storage privilege | API/MLflow to MinIO boundary | Service receives root credentials | Per-service MinIO policies and file-backed service credentials | MinIO policy correctness and root lifecycle remain operator responsibilities |
| Mutable or vulnerable images | CI to host deployment boundary | Tag retargeting or vulnerable base | Digest-pinned API base, immutable application tag policy, Trivy and SBOM gates | External images still need digest pinning and update review |
| Artifact tampering | MLflow/MinIO boundary | Replace model or backup object | Checksums, restricted buckets, optional Cosign verification, isolated restore drill | Signing identity and object versioning are not managed here |
| Backup theft | Backup storage boundary | Copy local backup or encryption key | Optional `age`, restrictive paths, separate key guidance, checksum manifest | Local default is not off-host DR; key custody and retention remain open |
| Log secret leakage | Application and diagnostics boundary | Header, env, or secret appears in logs | Redaction, no raw key audit fields, diagnostics archive deny-list | New third-party logs need review; test with planted markers |
| Unauthorized deployment | CI to staging SSH boundary | Compromised workflow or SSH credential | Manual protected environment, pinned actions, strict host-key checks, input validation | VM account and sudo policy require operator hardening |
| Compromised CI credential | Pull request to deployment boundary | Untrusted code receives deploy secret | Deploy workflow is manual and environment-scoped; read-only permissions | Branch protection and environment reviewers must be configured in GitHub |
| Lateral movement | Service-to-service boundary | Compromised service reads unrelated secret or port | Narrow Compose networks and per-service secret mounts | Docker daemon remains a high-trust control plane |
| TLS/header weakness | Proxy to client boundary | Downgrade, clickjacking, or oversized request | TLS 1.2/1.3 policy, body limit, security headers, metrics blocked at proxy | Certificates, HSTS rollout, and external validation remain deployment tasks |
| Diagnostic archive exposure | Operator artifact boundary | Archive includes key/cert/env data | Explicit archive file list, redaction, forbidden-path check | Logs can still contain sensitive business data and require retention controls |

## Validation Evidence

Run the static validator before staging deployment:

```bash
python scripts/validate_infrastructure_security.py
deploy/staging/scripts/validate-secrets.sh --secret-dir=/opt/modelops/secrets
```

The CI security job also runs Bandit, pip-audit, Gitleaks, Trivy filesystem,
Trivy configuration and image scans, and Syft SBOM generation. These controls
reduce risk but do not prove exploit resistance, provenance, or compliance.
