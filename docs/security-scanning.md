# Security Scanning

This project uses baseline security scanning for the local portfolio codebase and
Docker runtime. These checks are useful gates, not a replacement for production
security review.

## CI Scans

GitHub Actions runs a `security` job after the normal quality gates:

- `scripts/run_pip_audit_gate.py` for Python dependency vulnerability scanning
  with its reviewed exception policy.
- `bandit -r src tests --skip B101` for Python static security scanning.
- `gitleaks detect --source . --config .gitleaks.toml --redact --verbose` for
  secret scanning.
- `trivy fs .` for repository filesystem vulnerability scanning.
- `trivy image modelops-api:latest` for API image vulnerability scanning.
- Syft SBOM generation as `sbom/syft-sbom.spdx.json`.

The job uploads `security-and-sbom-artifacts` with JSON reports for pip-audit,
Bandit, Trivy filesystem, Trivy image, and the Syft SBOM when those files are
produced.

The pip-audit exception is limited to `CVE-2025-69872` for DVC's `diskcache`
dependency, which has no fixed version in the audit output. Its owner,
mitigation, and review date are version-controlled in
[`configs/security/pip-audit-exceptions.json`](../configs/security/pip-audit-exceptions.json).
The reusable gate preserves the JSON report and fails for malformed reports,
unexpected tool failures, expired exceptions, or any vulnerability not covered
by that exact record.
The Bandit `B101` skip is limited to assert statements in tests. The Gitleaks
configuration allowlists only documented local placeholder values from
`.env.example` and `docker-compose.yml`. The `# nosec B104` in
`src/modelops/core/config.py` documents the intentional local Docker bind
default.

## Local Commands

Install the Python security tools:

```powershell
pip install -e ".[security]"
```

Run the local scans:

```powershell
python scripts/run_pip_audit_gate.py `
  --output security-reports/pip-audit-report.json `
  --ignore-vuln CVE-2025-69872
bandit -r src tests --skip B101
gitleaks detect --source . --config .gitleaks.toml --redact --verbose
trivy fs .
docker compose build api
trivy image modelops-api:ci
syft . -o spdx-json=sbom/syft-sbom.spdx.json
```

## Handling Findings

- Confirm whether the finding is reachable in this project.
- Prefer dependency upgrades or code fixes over ignores.
- If an ignore is unavoidable, scope it to the exact finding and document why.
- Never commit real secrets. `.env` is ignored; `.env.example` contains local
  demo placeholders only.

## Phase 82 Infrastructure Gates

CI also validates the staging Compose security contract, scans the staging
configuration, builds and scans the staging API and MLflow images, and uploads
separate SBOMs for both images. The blocking policy is critical findings and
high findings unless a documented, owned, expiring exception is approved;
medium and low findings remain reportable. Action references are pinned to
immutable commit SHAs, and the manual staging deployment is protected by a
GitHub environment rather than a pull-request workflow.
