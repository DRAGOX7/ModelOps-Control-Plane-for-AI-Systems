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
