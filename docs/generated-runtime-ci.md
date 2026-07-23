# Generated Project Runtime CI

GitHub Actions validates all supported Template v2 projects in fresh Linux
runners through the `generated-project-runtime` matrix job. Each matrix entry
generates a unique local Copier project, installs it into the runner, imports
the FastAPI app, starts Uvicorn on an isolated port, and removes temporary
output after completion.

The matrix covers tabular (`8121`), image (`8122`), text (`8123`), and
deterministic RAG (`8124`). RAG smoke checks validate grounded retrieval,
citations, insufficient context, invalid questions, and bounded `top_k`.

## Text Validation

The text/ONNX/synchronous/CPU starter runs offline positive and negative single
predictions, an ordered JSON batch, and an empty-input rejection check. It does
not expose file batch and uses port `8123` in the parent repository matrix.

## Tabular Validation

The tabular/sklearn/synchronous/CPU starter must report liveness and readiness,
serve a valid single prediction, JSON batch prediction, and CSV multipart batch
upload, and reject a request with missing features. Its workload manifest must
declare single prediction plus JSON and file batch capabilities.

## Image Validation

The image/ONNX/synchronous/CPU starter generates its deterministic local fixture
model and serves multipart PNG uploads. CI verifies deterministic
`red_dominant` and `blue_dominant` labels, class probabilities, corrupted image
rejection, unsupported MIME rejection, and a manifest with batch capabilities
disabled. It uses CPU only; expected GPU VRAM usage is 0 GB.

## Process Safety And Diagnostics

The validator has bounded liveness/readiness retries and request timeouts. It
terminates Uvicorn in `finally`, force-kills only after graceful termination
times out, and captures server output in a per-run log file. When a check fails,
the log content is included in the failure message. Generated projects use a
unique package identity so editable-install metadata cannot leak between runs.

Run any supported workload locally:

```powershell
python scripts/validate_generated_runtime.py --workload tabular
python scripts/validate_generated_runtime.py --workload image
python scripts/validate_generated_runtime.py --workload text
python scripts/validate_generated_runtime.py --workload rag
```

This is evidence that the four supported generated reference workloads can
start and serve their workload-specific requests in a clean Linux runner. It is not production
deployment or capacity certification.

Template v2 also renders a self-contained CI/CD workflow for each generated
project. That workflow repeats the quality gates, adds workload-specific
security and Docker checks, uploads short-lived evidence, and runs the same
bounded runtime smoke path. See [generated-project-cicd.md](generated-project-cicd.md).
