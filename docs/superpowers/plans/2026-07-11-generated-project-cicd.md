# Generated Project CI/CD Workflows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Add workload-aware quality, security, Docker, and runtime workflows to generated Template v2 projects.

**Architecture:** Keep workflow rendering in the Copier template and keep operational checks in generated Python scripts. Render jobs and steps from the existing workload/capability variables so unsupported commands are absent from output.

**Tech Stack:** Copier/Jinja, GitHub Actions YAML, Python 3.11, FastAPI, pytest, Ruff, mypy, Bandit, pip-audit, Gitleaks, Trivy, Syft, Docker Compose.

## Global Constraints

- Main application behavior, API routes, OpenAPI, Docker services, authentication, rate limits, monitoring, and version 0.3.0 remain unchanged.
- Only tabular sklearn synchronous CPU and image ONNX synchronous CPU generated workloads are supported.
- Generated workflows do not push images or deploy to staging/production.
- No real secrets or model artifacts are uploaded.

### Task 1: Add workflow contract tests

**Files:** Modify `tests/unit/test_template_v2.py`; modify `tests/unit/test_ci_dependency_contract.py` if shared static assertions belong there.

- [ ] Add assertions for tabular and image generated workflow jobs, permissions, action versions, dependency installation, workload-specific smoke commands, and absence of opposite-workload commands.
- [ ] Add assertions for no Gitleaks `args`, full checkout history, `GITHUB_TOKEN`, no license or insecure Node fallback, no broad `continue-on-error`, and no unresolved template syntax.
- [ ] Run the focused tests and confirm they fail because the template still has only `quality-gates`.

### Task 2: Add generated dependency groups and scripts

**Files:** Modify `templates/ai-modelops-template/project/pyproject.toml.jinja`; create generated `scripts/validate_workload_manifest.py.jinja`; create generated `scripts/ci_quality.py.jinja`; create generated `scripts/ci_runtime_smoke.py.jinja`.

- [ ] Render explicit `test` and `security` groups, preserving tabular/image runtime dependencies and adding security tools only to the security group.
- [ ] Implement manifest validation with clear non-zero failures and no secret output.
- [ ] Implement quality checks for import and generated workload manifest validation.
- [ ] Implement bounded Uvicorn startup, liveness/readiness polling, tabular checks, image fixture checks, and `finally` cleanup.
- [ ] Run template generation and focused script tests to establish green behavior.

### Task 3: Render the complete generated workflow

**Files:** Replace `templates/ai-modelops-template/project/.github/workflows/ci.yml.jinja`.

- [ ] Add minimal permissions and Python 3.11 setup.
- [ ] Render quality, optional security, optional Docker build, and runtime smoke jobs without dangling dependencies.
- [ ] Configure Gitleaks v3 with full history, `GITHUB_TOKEN`, comments disabled, artifact upload enabled, no `args`, no license, and no insecure fallback.
- [ ] Add short-retention artifact uploads for test/security/SBOM/runtime logs using `if-no-files-found: ignore`.
- [ ] Add workload-specific runtime commands and cleanup.
- [ ] Parse rendered workflows and run generated workflow contract tests.

### Task 4: Extend template validation and documentation

**Files:** Modify `scripts/validate-template.ps1`; create `docs/generated-project-cicd.md`; modify `README.md`, `docs/template-v2.md`, `docs/template-validation.md`, `docs/template-conditional-rendering.md`, `docs/generated-runtime-ci.md`, `docs/cv-reference-workload.md`, `docs/production-hardening.md`, and `docs/release-checklist.md`.

- [ ] Validate generated YAML, referenced scripts, capability pruning, security configuration, and minimal permissions in PowerShell.
- [ ] Document generated job structure, workload checks, artifacts, conditional rendering, and limitations without claiming deployment automation.
- [ ] Run both generated validation flows and verify output directories remain ignored/removed.

### Task 5: Run repository and generated-project verification

**Files:** No source changes expected.

- [ ] Run OpenAPI export and confirm 32 paths with no unintended diff.
- [ ] Run Ruff, format, pytest, mypy, DVC, Compose config, Bandit, and `git diff --check`.
- [ ] Run PowerShell template validation and both generated runtime validators.
- [ ] Report changed files, generated workflow design, validation results, and exact non-committing git commands.
