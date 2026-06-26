# Template Validation

Validation date: 2026-06-26

## Template Under Test

- Template path: `templates/ai-modelops-template/`
- Template engine: Copier
- Generated validation project: `sentiment-modelops-validation`
- Generation location: `tmp/template-validation/`
- Git tracking: generated output is ignored by `.gitignore` and should not be
  committed.

## Variables Used

| Variable | Value |
| --- | --- |
| `project_name` | `Sentiment ModelOps Validation` |
| `project_slug` | `sentiment-modelops-validation` |
| `package_name` | `sentiment_modelops` |
| `app_name` | `sentiment-modelops-api` |
| `model_name` | `sentiment-classifier` |
| `model_alias` | `champion` |
| `task_type` | `classification` |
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
| `src/sentiment_modelops/` | Present |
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
  --data task_type="classification" `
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
```

## Results

- Copier generation completed successfully.
- Required scaffold paths were present.
- Generated `pyproject.toml` used `sentiment-modelops-validation`.
- Generated imports used `sentiment_modelops`.
- No unrendered `{{ ... }}` placeholders were found in generated source/tests.
- `docker compose config` passed in the generated project.
- `ruff check .` passed in the generated project.
- `ruff format --check .` passed in the generated project.
- `pytest` passed with `1 passed`.

## Known Limitations

- The generated project is a starter scaffold, not a working trained sentiment
  model system.
- Feature schema, training data loading, prediction logic, drift logic,
  evaluation metrics, and sample request bodies still require project-specific
  implementation.
- The generated Docker stack was syntax-validated with `docker compose config`;
  full container build and runtime validation were not run for this template
  validation pass.
- The generated project uses local demo credentials and is not production-ready.

## Template Bugs Found

No template bugs were found during this validation pass.

## Next Improvements

- Add CI validation that generates the template into a temporary directory.
- Add matrix generation tests for multiple task types and package names.
- Add at least one generated example for a text classification task.
- Add template semantic versioning and a changelog.
- Add optional generated tests for API auth, load testing, and security scanning
  once those concerns are promoted into the template.
