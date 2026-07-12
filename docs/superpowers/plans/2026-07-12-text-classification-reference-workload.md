# Text Classification Reference Workload Implementation Plan

> **For agentic workers:** This plan is being executed inline after design approval. No commit will be created automatically.

**Goal:** Add a deterministic CPU ONNX text-classification reference workload and make Template v2 generate and validate it without changing the deployed tabular API.

**Architecture:** The concrete workload will own tokenization, ONNX fixture generation, serving serialization, monitoring observations, and cached composition. The template will render equivalent standalone text files through explicit Copier conditionals; generated runtime validation and CI will exercise the text workload offline.

**Tech Stack:** Python 3.10+, FastAPI, Pydantic, NumPy, ONNX, ONNX Runtime, Copier, pytest, Ruff, mypy.

## Global Constraints

- Preserve the main API, OpenAPI path count, model registry behavior, and version 0.3.0.
- Support only text classification with ONNX, synchronous serving, and CPU execution.
- Do not add LLM, RAG, embeddings, vector databases, streaming, audio, object detection, or GPU support.
- Do not include raw text in logs or monitoring records.
- Keep generated text projects free of tabular/image-only dependencies.

### Task 1: Concrete Text Workload

Create the text contract, tokenizer, schemas, deterministic ONNX fixture, adapter, serving contract, monitoring contract, and cached composition. Add focused unit tests for deterministic labels, validation, caching, readiness, monitoring, and no raw-text leakage.

### Task 2: Template v2 Text Branch

Extend Copier validation, manifest, settings, dependencies, routes, prediction, serving/monitoring contracts, composition, task files, README, and generated tests for text classification. Ensure unsupported combinations remain rejected and image/tabular pruning remains unchanged.

### Task 3: Generated Validation and CI

Add text answers and checks to `scripts/validate_generated_runtime.py`, `scripts/validate-template.ps1`, generated CI smoke scripts, and the parent CI workload matrix using port 8123.

### Task 4: Documentation and Verification

Add `docs/nlp-text-classification-reference.md`, update architecture/template/production/release docs, export the unchanged main OpenAPI, and run the complete requested verification suite.
