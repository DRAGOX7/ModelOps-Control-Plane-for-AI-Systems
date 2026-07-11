# DenseNet121 ONNX Reference Model Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Add a profile-aware DenseNet121 ONNX reference model while preserving the deterministic fixture, shared contracts, and main tabular application.

**Architecture:** Add a small profile/configuration layer to the concrete and generated image workloads. The existing adapter owns one cached ONNX session and delegates profile-specific preprocessing and labels to shared helpers. Export, registration, and benchmarking remain optional CLI scripts outside the API runtime.

**Tech Stack:** FastAPI contracts, ONNX Runtime CPU, NumPy, Pillow, ONNX, optional PyTorch/torchvision export, MLflow registration, Copier/Jinja, pytest, Ruff, mypy.

## Global Constraints

- Do not change the main tabular API, routes, OpenAPI schemas, monitoring behavior, authentication, rate limits, Docker services, or version 0.3.0.
- Keep the existing tiny deterministic ONNX fixture for unit tests and offline CI.
- Default generated and CI profile is `fixture`.
- Real profile requires explicit model and ImageNet label artifacts and never falls back silently.
- Do not commit downloaded weights or large ONNX binaries.
- Do not import PyTorch or torchvision from API runtime modules.
- Do not claim real export, latency, throughput, or memory results unless executed.

### Task 1: Add failing profile/configuration tests

**Files:** Modify concrete image tests; add `tests/unit/test_image_model_profiles.py`; extend template tests.

- [ ] Assert fixture defaults, supported profiles, positive input size validation, missing real model/labels, and unsupported profiles.
- [ ] Assert fixture behavior and generated CI remain deterministic/offline.
- [ ] Assert template accepts `image_model_profile`, renders it into config/metadata, and keeps fixture as the default.
- [ ] Run focused tests and confirm they fail because profile configuration does not yet exist.

### Task 2: Implement concrete profile/configuration and metadata helpers

**Files:** Modify `src/modelops/reference_workloads/image_classification/`; add profile/configuration and artifact metadata modules where useful; update ignored artifact paths.

- [ ] Implement `fixture`/`real` profile validation, explicit path requirements, positive input-size validation, label loading, SHA-256 verification, and safe metadata parsing.
- [ ] Preserve the existing fixture constants and generated fixture model.
- [ ] Add readiness metadata fields for profile, architecture, input size, class count, provider, and checksum.
- [ ] Run focused profile and metadata tests to green.

### Task 3: Extend the concrete image adapter and monitoring metadata

**Files:** Modify concrete image adapter, serving schemas/contract only where backward-compatible, monitoring contract, composition, and tests.

- [ ] Add profile-aware preprocessing: fixture resize/scale and DenseNet resize/crop, RGB conversion, float32 scaling, ImageNet normalization, HWC-to-CHW, and batch dimension.
- [ ] Keep one ONNX session cache and reset it when the selected artifact changes or reload is requested.
- [ ] Load dynamic labels and produce bounded sorted top-k results without expanding fixture responses unexpectedly.
- [ ] Add profile/model metadata to observations while preserving existing fields and fixture assertions.
- [ ] Run concrete image workload tests and verify no PyTorch import is reachable from runtime modules.

### Task 4: Add export, registration, and benchmark tooling

**Files:** Create `scripts/export_densenet121_onnx.py`, `scripts/register_image_model.py`, and optional `scripts/benchmark_image_model.py`; modify root `pyproject.toml`; add tests for pure metadata/export helpers.

- [ ] Add an optional `image-export` group containing `onnx`, `torch`, and `torchvision`; keep API dependencies unchanged.
- [ ] Export evaluation-mode DenseNet121 with input `input`, output `logits`, dynamic batch, ONNX validation, labels, and metadata checksum.
- [ ] Register only after validating artifacts; use model name `image-classifier`, optional staging alias, and explicit confirmation for champion.
- [ ] Benchmark only when an artifact is supplied, with no CI thresholds and no fabricated results.
- [ ] Run script help/validation tests without network access.

### Task 5: Integrate the profile into Template v2

**Files:** Modify `templates/ai-modelops-template/copier.yml`, generated config/adapter/task/README/pyproject/CI templates, and template tests/validators.

- [ ] Add `image_model_profile` choices `fixture` and `densenet121`, defaulting to `fixture`.
- [ ] Render profile and artifact paths into generated settings/manifest, keep fixture CI offline, and reject invalid real-profile combinations or missing explicit files at startup.
- [ ] Keep export dependencies separate and exclude PyTorch/torchvision from generated API runtime dependencies.
- [ ] Update generated docs and validation assertions for both profiles without changing the default runtime smoke path.
- [ ] Run generated tabular and fixture-image runtime validation; do not download DenseNet weights in CI.

### Task 6: Update documentation and run all regression gates

**Files:** Create `docs/densenet121-onnx-reference.md`; update README, CV workload, adapter/serving/monitoring/template/CI/production/release docs.

- [ ] Document fixture versus real profiles, preprocessing, labels, artifact policy, MLflow staging registration, CPU runtime, file-size/memory considerations, and limitations.
- [ ] State that the real model must be supplied explicitly and is not bundled.
- [ ] Run OpenAPI export, Ruff, pytest, mypy, DVC, Compose config, Bandit, diff check, template validator, and both generated runtime validators.
- [ ] Optionally run real export/registration/benchmark only if dependencies and network are available, reporting exact results.
- [ ] Provide exact non-committing git add and commit commands.
