# AI ModelOps Template

This is an early Copier template for starting a local-first ModelOps project from
the same architecture used by the concrete ModelOps Control Plane portfolio
project.

It is intentionally lightweight. The generated project includes the service
boundaries, Docker Compose stack, configuration files, and TODO placeholders
needed to adapt the system to a new ML or AI task.

## Generate A Project

Install Copier if needed:

```powershell
pip install copier
```

Generate a new project from the repository root:

```powershell
copier copy templates/ai-modelops-template ../my-new-modelops-project
```

Copier will prompt for project names, package names, model registry settings,
task metadata, and service ports.

## Reusable Parts

- FastAPI serving skeleton
- MLflow tracking and registry wiring
- Docker Compose services for API, trainer, MLflow, PostgreSQL, MinIO, Prometheus, and Grafana
- Trainer runtime boundary
- Evaluation, monitoring, and registry package boundaries
- Prometheus and Grafana provisioning layout
- GitHub Actions quality and Compose smoke workflow
- Windows PowerShell demo script entrypoint

## Customize Per Project

- Feature schema and validation
- Training code and data loading
- Prediction request and response contracts
- Evaluation metrics and promotion gates
- Drift logic and monitoring summaries
- Sample request bodies and CSV examples
- Model-specific documentation and screenshots

## Template Variables

- `project_name`
- `project_slug`
- `package_name`
- `app_name`
- `model_name`
- `model_alias`
- `task_type`
- `target_column`
- `positive_class_label`
- `negative_class_label`
- `api_port`
- `mlflow_port`
- `grafana_port`
- `prometheus_port`
