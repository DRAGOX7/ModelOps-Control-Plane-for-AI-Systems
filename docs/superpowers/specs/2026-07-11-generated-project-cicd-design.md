# Generated Project CI/CD Workflows Design

**Goal:** Render workload-aware CI/CD workflows for Template v2 projects without changing the main ModelOps application.

The template will render a four-job workflow: quality, optional security, optional Docker build, and runtime smoke. Capability flags in `configs/workload.yaml` will control whether jobs and steps exist, so generated workflows contain no dangling `needs` or disabled workload commands. Small generated Python scripts will own manifest validation, deterministic request payloads, bounded startup waits, workload-specific checks, and cleanup.

Tabular projects will validate single prediction, JSON batch, CSV upload, and invalid input. Image projects will validate the deterministic ONNX fixture through red and blue image requests plus corrupt-image and unsupported-MIME rejection. Security uses Bandit, pip-audit, Gitleaks v3 with full history and minimal permissions, Trivy, and Syft when the corresponding capability is enabled. Docker images are built but never pushed.

The main repository runtime, API contract, Docker services, and release version remain unchanged. Template tests will render both supported workloads, parse the resulting workflow, verify capability pruning and dependency groups, and run generated quality/runtime checks where local tooling permits.
