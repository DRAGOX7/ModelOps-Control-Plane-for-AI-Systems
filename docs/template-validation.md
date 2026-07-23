# Template Validation

Validation date: 2026-07-06

## Template Under Test

- Template path: `templates/ai-modelops-template/`
- Template engine: Copier
- Generated validation project: `sentiment-modelops-validation`
- Generation location: `tmp/template-validation/`
- Git tracking: generated output is ignored by `.gitignore` and should not be
  committed.
- Template version: v2 workload-selection scaffold

The validation matrix now includes the deterministic text ONNX profile in
addition to the tabular and image profiles.

## Variables Used

| Variable | Value |
| --- | --- |
| `project_name` | `Sentiment ModelOps Validation` |
| `project_slug` | `sentiment-modelops-validation` |
| `package_name` | `sentiment_modelops` |
| `app_name` | `sentiment-modelops-api` |
| `model_name` | `sentiment-classifier` |
| `model_alias` | `champion` |
| `task_modality` | `tabular` |
| `task_type` | `classification` |
| `model_framework` | `sklearn` |
| `serving_mode` | `synchronous` |
| `hardware_target` | `cpu` |
| `target_column` | `label` |
| `positive_class_label` | `positive` |
| `negative_class_label` | `negative` |

Default service ports were used:

- `api_port`: `8000`
- `mlflow_port`: `5000`
- `grafana_port`: `3000`
- `prometheus_port`: `9090`

## Structure Checklist

| Required path | Result |
| --- | --- |
| `README.md` | Present |
| `pyproject.toml` | Present |
| `docker-compose.yml` | Present |
| `dvc.yaml` | Present |
| `.env.example` | Present |
| `.github/workflows/ci.yml` | Present |
| `configs/workload.yaml` | Present |
| `src/sentiment_modelops/` | Present |
| `src/sentiment_modelops/adapters/` | Present |
| `src/sentiment_modelops/serving/contracts/` | Present |
| `src/sentiment_modelops/monitoring/contracts/` | Present |
| `src/sentiment_modelops/tasks/` | Present |
| `src/sentiment_modelops/composition/` | Present |
| `tests/` | Present |
| `scripts/demo.ps1` | Present |
| `infra/docker/` | Present |
| `infra/prometheus/` | Present |
| `infra/grafana/` | Present |

## Commands Attempted

Generated with:

```powershell
.\.venv\Scripts\copier.exe copy templates/ai-modelops-template tmp/template-validation --defaults `
  --data project_name="Sentiment ModelOps Validation" `
  --data project_slug="sentiment-modelops-validation" `
  --data package_name="sentiment_modelops" `
  --data app_name="sentiment-modelops-api" `
  --data model_name="sentiment-classifier" `
  --data model_alias="champion" `
  --data task_modality="tabular" `
  --data task_type="classification" `
  --data model_framework="sklearn" `
  --data serving_mode="synchronous" `
  --data hardware_target="cpu" `
  --data target_column="label" `
  --data positive_class_label="positive" `
  --data negative_class_label="negative"
```

Validation commands:

```powershell
docker compose config
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\mypy.exe src tests
```

## Results

- Copier generation completed successfully.
- Required Template v2 scaffold paths were present.
- Generated `configs/workload.yaml` selected the tabular model, serving, and
  monitoring contracts.
- Phase 67 extended validation to also generate the image/ONNX/synchronous/CPU
  scaffold with JSON batch and file batch disabled.
- Phase 68 validates conditional rendering: each generated project contains
  only its selected adapter, serving/monitoring contracts, task package,
  dependencies, and routes. The incompatible workload implementation is absent.
- Generated `pyproject.toml` used `sentiment-modelops-validation`.
- Generated imports used `sentiment_modelops`.
- No unrendered `{{ ... }}` placeholders were found in generated source/tests.
- `docker compose config` passed in the generated project.
- `ruff check .` passed in the generated project.
- `ruff format --check .` passed in the generated project.
- `pytest` passed.
- `mypy src tests` passed.
- Phase 69 adds a separate CI runtime matrix that generates, installs, starts,
  and exercises all four supported workload shapes on clean Linux runners. See
  [generated-runtime-ci.md](generated-runtime-ci.md).

## Known Limitations

- Template v2 currently supports tabular/sklearn, image/onnx, text/onnx, and
  deterministic RAG synchronous CPU reference starters.
- Production NLP, production LLM/RAG, object detection, segmentation, video,
  streaming, CUDA, and production CV workloads are explicit future extension
  points, not implemented generated runtimes.
- Real feature schema, training data loading, model logic, drift logic,
  evaluation metrics, and sample request bodies still require project-specific
  implementation.
- The generated Docker stack was syntax-validated with `docker compose config`;
  full container build and runtime validation were not run for this template
  validation pass.
- The generated project uses local demo credentials and is not production-ready.

## Template Bugs Found

Phase 70 fixed three generated-CI issues: GitHub Actions expressions needed
escaping at the Copier boundary, workload-specific smoke imports needed
conditional rendering, and generated runtime scripts needed editable
installation before execution. Both supported workloads now pass the expanded
workflow and runtime validation.

## Next Improvements

- Add CI validation that runs `scripts/validate-template.ps1`.
- Add CI matrix validation for each supported generated workload.
- Add template semantic versioning and a changelog.
- Add optional generated tests for API auth, load testing, and security scanning
  once those concerns are promoted into the template.
- Keep the generated CI/CD matrix aligned with supported workload capabilities
  as new template options are introduced.
