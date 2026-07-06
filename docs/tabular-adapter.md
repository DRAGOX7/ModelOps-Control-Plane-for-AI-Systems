# Tabular Breast-Cancer Adapter

The existing tabular breast-cancer workload now runs through the
`ModelAdapter` contract. It remains the only adapter wired into the deployed
product API. A separate lightweight ONNX image-classification reference adapter
exists for Template v2 validation, but it is not production CV serving.

## Adapter Identifier

```text
tabular_breast_cancer
```

Application composition registers this adapter under the stable name above.
The generic `modelops.adapters` package does not import or auto-register task
packages.

## Runtime Flow

Existing serving code now routes prediction work through:

```text
validate_input -> preprocess -> predict -> postprocess
```

The adapter preserves the existing public API behavior:

- `/predict`
- `/predict/batch`
- `/predict/batch/file`
- `/v1/predictions`
- `/v1/predictions/batch`
- `/v1/predictions/batch/file`
- `/v1/health/ready`

Routes, schemas, response fields, prediction labels, probability fields, model
registry name, and champion alias are unchanged.

## What The Adapter Owns

`TabularBreastCancerAdapter` owns the task-specific serving mechanics:

- ordered breast-cancer feature validation
- conversion from validated rows into the model input frame
- vectorized prediction for single and batch requests
- class-label mapping
- probability extraction from either model DataFrame output or `predict_proba`
- adapter readiness details

It reuses the canonical task contract in
`modelops.tasks.tabular_breast_cancer.contract`.

## Model Cache Strategy

The adapter does not create a second independent model cache. It receives the
existing `load_champion_model` callable from serving composition. That callable
keeps the existing process-local `lru_cache`, so reload, rollback, and promotion
flows continue to invalidate and refresh the same cached champion model.

The adapter object itself is cached once per API process by
`modelops.serving.adapters.get_prediction_adapter()`. Model loading remains
owned by the existing model loader.

## Application Composition

Registration happens in `modelops.serving.adapters`:

```python
registry = AdapterRegistry()
registry.register("tabular_breast_cancer", lambda: TabularBreastCancerAdapter(...))
```

This keeps the reusable adapter registry task-agnostic while allowing the
current application to select its concrete workload.

## Limitations

- Only the tabular adapter is wired into the current product API.
- The public request schemas are still breast-cancer/tabular specific.
- This is not multi-modal serving.
- Future adapters need their own request schemas, validation, metrics review,
  contract tests, and runtime wiring.


## Serving Contract Pair

The adapter is paired with `TabularBreastCancerServingContract` in application composition. The serving contract owns API transport concerns:

- single-request feature extraction
- JSON batch row conversion
- CSV feature-column validation and numeric conversion
- single prediction response serialization
- batch response and report serialization
- capability declarations for single, JSON batch, and file batch prediction

This keeps the adapter focused on model execution while preserving the existing public API and OpenAPI component names through compatibility re-exports from `modelops.serving.schemas`.
## Monitoring Contract Pair

The tabular workload is also paired with `TabularBreastCancerMonitoringContract`. That contract owns prediction observation records, prediction summaries, numeric feature distributions, PSI/KS drift analysis, severity labels, and drift report formatting. Operational HTTP and Prometheus metrics remain generic platform telemetry.
