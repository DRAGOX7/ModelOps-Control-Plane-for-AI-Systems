# Release Artifacts

ModelOps Control Plane generates release and security evidence for local review
and GitHub Actions CI. These artifacts support supply-chain inspection; they do
not by themselves prove production readiness.

## Current Evidence Package: v0.4.1

The v0.4.1 package is defined in the [artifact inventory](releases/v0.4.1-artifact-inventory.md)
and validated by `scripts/generate_release_evidence.py`. It records OpenAPI
version/path-count evidence, quality-gate summaries, security and SBOM artifact
checksums, local performance references, deployment decisions, and explicit
limitations. Remote staging remains pending without an external host, and
image signing is recorded as not performed without an approved identity.

Generate and validate the local package with:

```powershell
python scripts/generate_release_evidence.py --version 0.4.1 --strict --allow-missing-remote-staging
python scripts/validate_release_evidence.py reports/releases/v0.4.1/release-evidence.json --version 0.4.1
python scripts/generate_release_checksums.py --root reports/releases/v0.4.1
python scripts/generate_release_checksums.py --root reports/releases/v0.4.1 --verify
```

The manual [release workflow](../.github/workflows/release.yml) repeats the
blocking security scans and image SBOM generation before uploading the package.

## SBOM

An SBOM, or software bill of materials, lists software components included in a
repository or image. This project uses Syft for SBOM generation.

Local command:

```powershell
mkdir sbom
syft . -o spdx-json=sbom/syft-sbom.spdx.json
```

If Syft is not installed:

```powershell
winget install Anchore.Syft
```

CI generates:

```text
sbom/syft-sbom.spdx.json
```

## Security Scan Reports

CI also writes JSON reports for baseline security scanners:

| Artifact | Tool | What it shows |
| --- | --- | --- |
| `security-reports/pip-audit-report.json` | pip-audit | Known Python dependency vulnerabilities. |
| `security-reports/bandit-report.json` | Bandit | Python static security findings. |
| `security-reports/trivy-fs-report.json` | Trivy filesystem scan | Vulnerabilities and misconfigurations found in the repository filesystem. |
| `security-reports/trivy-image-report.json` | Trivy image scan | Vulnerabilities in the built API container image. |
| `sbom/syft-sbom.spdx.json` | Syft | SPDX JSON SBOM for release review. |

GitHub Actions uploads these files as the `security-and-sbom-artifacts`
workflow artifact from the `security` job.

## Local Report Paths

Generated local outputs are intentionally ignored by Git:

```text
sbom/
security-reports/
```

Commit only curated examples if there is a specific reason to preserve a point
in time. Normal release evidence should come from CI artifacts.

## Limitations

- Scans are point-in-time and can become stale as vulnerability databases
  change.
- A clean SBOM or scan does not prove the system is production-secure.
- Reports need human triage, ownership, and documented exception handling.
- Local demo credentials in `.env.example` are placeholders, not production
  secrets.

## Future Improvements

- Signed releases.
- SLSA provenance.
- Artifact attestation.
- Container image signing with Cosign or an equivalent tool.
- A documented vulnerability exception policy with expiry dates.
- Published release bundles containing OpenAPI, Postman, SBOM, and scan
  artifacts.

## Phase 82 Staging Evidence

The security workflow now produces configuration-scan output plus application
and MLflow image SBOMs. It also runs the infrastructure validator, which checks
secret-file wiring, network membership, published ports, dropped capabilities,
non-root API image construction, least-privilege policy files, and forbidden
secret markers. These artifacts are review evidence for the local staging
blueprint, not a signed provenance claim unless Cosign signing and verification
are explicitly performed.
