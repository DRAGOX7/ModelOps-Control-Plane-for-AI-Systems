# ModelOps Control Plane

A production-style MLOps control plane for model training, experiment tracking, model registry, deployment, monitoring, and rollback.

## Current Phase

Phase 1: Local Python/FastAPI foundation.

## Planned Architecture

dataset versioning → training → MLflow tracking → evaluation gate → model registry → FastAPI serving → monitoring → rollback

## Local Development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH="src"
uvicorn modelops.serving.app:app --reload --host 0.0.0.0 --port 8000
```

## Docker Training

Run model training and registry promotion with the dedicated trainer service:

```powershell
docker compose run --rm trainer
```

This is the preferred Docker path for training. It replaces running training from the API
container while preserving the API container command for compatibility.
