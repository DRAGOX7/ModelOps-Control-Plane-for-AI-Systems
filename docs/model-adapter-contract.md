# Model Adapter Contract

The `modelops.adapters` package defines a task-agnostic adapter contract for
future model-serving implementations. The contract exists to separate reusable
platform infrastructure from task-specific prediction mechanics.

Important current-state note: the existing tabular breast-cancer workload now
runs through the `ModelAdapter` contract. Only one adapter is implemented;
multi-modal, CV, NLP, and LLM support are not available yet. No routes, schemas,
prediction outputs, model aliases, or Docker behavior changed as part of the
adapter migration.

## Why This Layer Exists

The platform already owns authentication, rate limits, audit logging, request
timeouts, standardized errors, registry lifecycle helpers, metrics, and
operational checks. Those concerns should not know whether a task is tabular,
computer vision, NLP, or another model type.

The adapter contract gives each future task implementation a narrow place to
own model-specific details:

- input validation
- preprocessing
- prediction execution
- output formatting
- adapter-specific readiness information

## Lifecycle

Every `ModelAdapter` implementation provides this lifecycle:

```text
load_model
validate_input -> preprocess -> predict -> postprocess
readiness_details
```

Responsibilities:

- `adapter_name`: stable adapter identifier used by application composition.
- `load_model`: load or refresh model resources.
- `validate_input`: validate raw caller input and return adapter-specific
  validated data.
- `preprocess`: convert validated input into the model input representation.
- `predict`: run the model and return raw prediction output.
- `postprocess`: convert raw prediction output into adapter-level prediction results. Public API response serialization belongs to the serving contract layer.
- `readiness_details`: report adapter readiness without serving traffic.

The base contract intentionally does not mention pandas, images, text,
scikit-learn, PyTorch, MLflow model names, breast-cancer features, class labels,
FastAPI, or Pydantic request schemas.

## Dependency Direction

Allowed direction:

```text
Application composition -> modelops.adapters
Task adapter -> modelops.adapters
Application composition -> selected task adapter
```

Disallowed direction:

```text
modelops.adapters -> modelops.tasks
modelops.adapters -> modelops.data
modelops.adapters -> modelops.training
modelops.adapters -> modelops.evaluation
modelops.adapters -> modelops.serving
modelops.adapters -> FastAPI/Pydantic request schemas
```

The generic adapter package is platform-level. It does not auto-register the
current tabular task and does not dynamically import adapters from strings.

## Factory And Registry

`AdapterRegistry` supports explicit registration by stable string name:

```python
from modelops.adapters import AdapterRegistry

registry = AdapterRegistry()
registry.register("fake", FakeAdapter)
adapter = registry.create("fake", threshold=0.5)
```

Registry behavior:

- duplicate names fail unless `replace=True` is explicitly passed
- unknown names raise `AdapterNotFoundError`
- adapter names are listed in deterministic sorted order
- constructor arguments are passed only to the registered callable
- no arbitrary import paths or dynamic code execution are used

## Example Pseudocode

```python
from typing import Any

from modelops.adapters import ModelAdapter


class FakeAdapter(ModelAdapter[dict[str, Any], dict[str, Any], list[float], int, dict[str, Any]]):
    @property
    def adapter_name(self) -> str:
        return "fake"

    def load_model(self) -> object:
        return object()

    def validate_input(self, raw_input: dict[str, Any]) -> dict[str, Any]:
        if "value" not in raw_input:
            raise ValueError("value is required")
        return raw_input

    def preprocess(self, validated_input: dict[str, Any]) -> list[float]:
        return [float(validated_input["value"])]

    def predict(self, model_input: list[float]) -> int:
        return int(model_input[0] > 0.5)

    def postprocess(self, raw_prediction: int) -> dict[str, Any]:
        return {"prediction": raw_prediction}

    def readiness_details(self) -> dict[str, Any]:
        return {"ready": True}
```

## Current Tabular Adapter

`TabularBreastCancerAdapter` is registered by application composition in
`modelops.serving.adapters`. It reuses the existing champion model loader and
does not create a second model cache. Future CV or NLP adapters can implement
the same contract later, but this project does not claim multi-modal support
yet.

## Relationship To Serving Contracts

`ModelAdapter` and `ServingContract` are intentionally separate:

- `ModelAdapter` owns model loading, domain input validation, preprocessing, inference, model-output postprocessing, and readiness details.
- `ServingContract` owns external request conversion, JSON batch conversion, CSV upload conversion, response serialization, batch report serialization, and capability declarations.

The current tabular breast-cancer workload pairs `TabularBreastCancerAdapter` with `TabularBreastCancerServingContract` in application composition. The generic adapter package remains task-agnostic and does not import the tabular task package.
## Monitoring Contract Pair

The adapter does not own operational telemetry or task-monitoring report construction. The selected monitoring contract converts adapter inputs and outputs into stored observations, prediction summaries, and drift reports. For the current workload this is `TabularBreastCancerMonitoringContract`.

## Template v2

Generated Template v2 projects include an `adapters` package and explicit
composition wiring for the selected adapter. The supported generated adapter is
`tabular_classification`; image, text, LLM, and object-detection adapters are
future work, not generated runtime claims.
