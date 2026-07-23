# Template v2

Template v2 generates fully runnable CPU reference projects for tabular
classification and a lightweight ONNX image-classification fixture. It still
rejects unsupported workload combinations instead of producing misleading
runtime code.

It also supports the deterministic offline RAG combination
`llm + generation + deterministic + synchronous + cpu`, including a generated
`POST /v1/generation/rag` reference path without provider or vector-database
dependencies.

## Supported Combinations

The complete generated implementations currently support:

| Setting | Supported value |
| --- | --- |
| `task_modality` | `tabular` |
| `task_type` | `classification` |
| `model_framework` | `sklearn` |
| `serving_mode` | `synchronous` |
| `hardware_target` | `cpu` |

and:

| `task_modality` | `text` |
| `task_type` | `classification` |
| `model_framework` | `onnx` |
| `serving_mode` | `synchronous` |
| `hardware_target` | `cpu` |

The text profile is an offline deterministic fixture with single and JSON batch
serving. File batch and image/tabular modules are pruned from generated text
projects.

| Setting | Supported value |
| --- | --- |
| `task_modality` | `image` |
| `task_type` | `classification` |
| `model_framework` | `onnx` |
| `serving_mode` | `synchronous` |
| `hardware_target` | `cpu` |
| `enable_json_batch` | `false` |
| `enable_file_batch` | `false` |
| `enable_drift_monitoring` | `true` |

Unsupported combinations fail during Copier generation with clear validation
messages. This prevents the template from silently generating broken or
misleading code for text, object-detection, generation, streaming, CUDA, LLM, or
production CV workloads.

## Workload Questions

The template asks for project identity, registry identity, workload selection,
runtime selection, capabilities, labels, and service ports:

- `project_name`, `project_slug`, `package_name`, `app_name`
- `model_name`, `model_alias`
- `task_modality`, `task_type`, `model_framework`
- `serving_mode`, `hardware_target`
- `enable_json_batch`, `enable_file_batch`, `enable_drift_monitoring`
- `enable_prometheus`, `enable_grafana`, `enable_backup_restore`
- `enable_security_scans`
- `target_column`, `positive_class_label`, `negative_class_label`
- `api_port`, `mlflow_port`, `grafana_port`, `prometheus_port`

## Generated Workload Manifest

Generated projects include:

```text
configs/workload.yaml
```

For the supported tabular path, the manifest records:

```yaml
workload:
  name: tabular_classification
  modality: tabular
  task_type: classification

contracts:
  model_adapter: tabular_classification
  serving_contract: tabular_classification
  monitoring_contract: tabular_classification

runtime:
  framework: sklearn
  serving_mode: synchronous
  hardware_target: cpu

capabilities:
  single_prediction: true
  json_batch: true
  file_batch: true
  drift_monitoring: true
```

For the supported image path, the manifest records `image_classification`
contracts, ONNX runtime, single prediction, no JSON/file batch, and drift
monitoring based on lightweight image statistics.

## Generated Architecture

Template v2 separates generated code into:

```text
src/<package>/adapters/
src/<package>/serving/contracts/
src/<package>/monitoring/contracts/
src/<package>/tasks/
src/<package>/composition/
```

The composition module explicitly pairs the selected `ModelAdapter`,
`ServingContract`, and `MonitoringContract`. It does not use arbitrary dynamic
imports.

## Conditional Rendering And Capability Pruning

Copier generates only the selected workload implementation. The tabular
reference includes tabular adapter/serving/monitoring contracts, the tabular
task package, pandas and scikit-learn, plus JSON and CSV batch routes. The image
reference includes image adapter/serving/monitoring contracts, the image task
package, ONNX/image dependencies, and image prediction routes. The incompatible
workload files, dependencies, and routes are absent rather than empty or unused.

See [template-conditional-rendering.md](template-conditional-rendering.md) for
the complete workload-to-files matrix and validation behavior.

## Generate

```powershell
copier copy templates/ai-modelops-template ../my-new-modelops-project
```

The default answers generate the supported tabular/sklearn/synchronous/cpu
starter. To generate the image starter, choose image classification with ONNX,
synchronous serving, CPU hardware, JSON batch disabled, and file batch disabled.
Unsupported combinations are rejected until a real workload reference
implementation exists.

## Validate

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-template.ps1
```

The validator generates all four supported reference workloads into
`tmp/template-validation/`, checks `configs/workload.yaml`, validates expected
and absent workload files, checks workload-specific dependencies and routes,
formats generated code, runs ruff, pytest, mypy, and validates `docker compose
config`. It removes the generated output by default; pass `-KeepOutput` to
inspect it.

## Generated Runtime CI

In addition to static generated-project checks, CI generates each supported
workload in a clean Linux runner, installs it, starts Uvicorn, verifies liveness
and readiness, and sends real workload-specific requests. Tabular validation
includes single, JSON batch, and CSV batch requests. Image validation uses the
deterministic local ONNX fixture with red and blue PNG uploads. See
[generated-runtime-ci.md](generated-runtime-ci.md).

Image generation accepts `image_model_profile=fixture|densenet121`. The
default `fixture` profile is the deterministic red/blue ONNX path used by CI.
The `densenet121` profile renders explicit artifact settings and fails
readiness when the supplied model or labels are missing. It does not download
weights or change generated CI behavior.

Generated projects also receive their own workload-aware quality, security,
Docker build, and runtime smoke workflow. See
[generated-project-cicd.md](generated-project-cicd.md).

## What Still Requires Customization

- Real feature schema and training data loading
- Real model training, evaluation gates, and MLflow registration logic
- Model-specific request/response examples
- Production drift thresholds and monitoring panels
- Any future text, object-detection, streaming, CUDA, or LLM adapters
- Real production CV models, datasets, metrics, and quality gates
