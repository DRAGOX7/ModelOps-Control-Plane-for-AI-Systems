# Generated Project CI/CD

Template v2 generated projects now include workload-aware CI workflows that
validate code quality, security, container builds, and real runtime predictions.
This applies to the supported generated workloads: tabular sklearn
classification, image ONNX classification, and text ONNX classification.
The matrix also validates the deterministic offline RAG workload on port `8124`.

## Job Structure

Each generated workflow has clear boundaries:

- `quality` installs the generated test group, verifies Ruff/pytest/mypy, checks
  the workload manifest, imports the application, and validates Compose when
  Docker support is enabled.
- `security` is rendered only when `enable_security_scans` is true. It runs
  Bandit, pip-audit, Gitleaks v3, Trivy filesystem/image scans, and Syft SBOM
  generation. Gitleaks uses full history, minimal read permissions, and the
  GitHub token without unsupported arguments or a license.
- `docker-build` builds the API image with a deterministic local CI tag and
  never pushes it.
- `runtime-smoke` starts the generated application with bounded waits and
  cleans up the process in all cases.

## Workload Checks

Tabular smoke checks cover liveness, readiness, a single prediction, JSON
batch, CSV/file batch, and invalid input rejection. Image smoke checks cover
the deterministic ONNX fixture, red and blue PNG predictions, corrupt image
rejection, and unsupported MIME rejection.

## Conditional Rendering

Copier renders only jobs and steps supported by the selected configuration.
Disabling security scans removes the security job; disabling Docker support
removes the Docker build and image scan; disabled batch capabilities do not
produce their smoke requests. The resulting workflow is checked for dangling
`needs` references and unresolved Copier syntax.

## Artifacts And Limits

Security reports, SBOMs, and runtime logs are uploaded with short retention
where the relevant job exists. Generated artifacts do not include API keys,
environment files, or model data. These workflows validate a CPU reference
scaffold; they are not deployment automation, production capacity tests, or a
replacement for workload-specific staging validation.

Generated CI always uses the offline `fixture` profile. Selecting the real
DenseNet121 profile changes local runtime configuration only; CI does not
download pretrained weights or require a large model artifact.
