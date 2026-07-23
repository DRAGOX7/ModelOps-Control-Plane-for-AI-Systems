# Verification Summary

## Passed locally

- Ruff check and format check.
- 447 collected tests passed in bounded shards; one existing skip and one
  existing MLflow integer-schema warning.
- Mypy: no issues in 272 source files.
- DVC DAG, local Compose config, and staging Compose config with the checked-in
  non-secret example environment.
- Bandit: zero issues.
- Requirements-file pip-audit: no known non-ignored vulnerabilities; one
  existing documented exception.
- OpenAPI export: version `0.4.0`, 56 paths, no route diff.
- Markdown links, release claims, focused release/CI/pip-audit contract tests,
  aggregate template validation, and four generated runtime validators.
- `git diff --check` and final worktree cleanliness.

## Not locally reproduced

Docker Desktop was unavailable, so container build, stack startup, operational
smoke, Trivy image/config scans, and live services were not run locally.
Successful CI run `29831279128` is the available security-scan evidence.

Strict local release-evidence generation intentionally failed because CI-only
security reports, SBOMs, and release verification summaries are absent from an
isolated worktree. This gate was not weakened; it is a correct missing-evidence
failure rather than a product defect.
