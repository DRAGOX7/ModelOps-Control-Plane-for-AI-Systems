# Monitoring Contracts

Monitoring contracts separate generic operational telemetry from task-specific model monitoring.

The current tabular breast-cancer workload now uses three pluggable boundaries:

- `TabularBreastCancerAdapter` for model loading, preprocessing, inference, postprocessing, and readiness.
- `TabularBreastCancerServingContract` for request conversion, CSV parsing, response serialization, and batch report serialization.
- `TabularBreastCancerMonitoringContract` for prediction observations, prediction summaries, numeric feature distributions, PSI/KS drift analysis, severity classification, and tabular drift report metadata.

Only tabular monitoring is implemented. CV, NLP, LLM, and multi-modal monitoring contracts are not yet supported.

## Operational Telemetry

Operational telemetry remains platform-level and task-agnostic:

- HTTP request counts
- latency metrics
- failures and standardized error counts
- request timeouts
- rate-limit rejections
- process and service health
- Prometheus scrape health

These metrics stay in the serving/metrics layer and are not part of the task monitoring contract.

## Task Monitoring Contract

The generic contract package lives under:

```text
src/modelops/monitoring/contracts/
```

It defines:

- `TaskMonitoringContract`
- `MonitoringCapability`
- `MonitoringContractError`
- `UnsupportedMonitoringCapabilityError`
- `InvalidMonitoringObservationError`

The generic package must not import task packages, training code, data pipeline code, FastAPI route modules, MLflow task implementations, or sklearn.

## Current Tabular Contract

The concrete implementation lives at:

```text
src/modelops/tasks/tabular_breast_cancer/monitoring_contract.py
```

It preserves current behavior for:

- stored JSONL prediction record shape
- ordered breast-cancer feature values
- class label and probability fields
- prediction summary response shape
- PSI calculation
- optional KS calculation and fallback behavior
- insufficient-data handling
- drift severity labels
- top drifted feature ordering
- drift report JSON shape

## Runtime Flow

Single prediction recording:

```text
adapter output
-> TabularBreastCancerMonitoringContract.create_observation
-> existing prediction JSONL store
```

Batch prediction recording:

```text
batch adapter inputs + prediction results
-> one monitoring observation per row
-> existing prediction JSONL store
```

Prediction summary:

```text
existing prediction JSONL store
-> TabularBreastCancerMonitoringContract.summarize_predictions
-> existing /monitoring/predictions/summary response
```

Drift report:

```text
reference data + stored prediction observations
-> TabularBreastCancerMonitoringContract.build_drift_report
-> existing /monitoring/drift/report response and report file
```

## Compatibility Strategy

Existing public helpers remain available:

- `modelops.monitoring.summary.build_prediction_summary`
- `modelops.monitoring.summary.get_prediction_summary`
- `modelops.monitoring.drift.build_drift_report`
- `modelops.monitoring.drift.generate_drift_report`

The lower-level pure helpers still support existing tests and compatibility. The route-facing summary and drift entrypoints delegate to the selected monitoring contract at runtime.

## Limitations

This is a boundary refactor only. It does not add new monitoring backends, alerting, scheduled drift jobs, CV/NLP/LLM metrics, or a second prediction store. Future workloads need their own monitoring contracts, deterministic drift/quality tests, and reviewed operational metrics.

## Template v2

Generated Template v2 projects include `src/<package>/monitoring/contracts/`
and explicit composition wiring for the selected monitoring contract. The
supported generated monitoring contract is `tabular_classification`; CV, NLP,
LLM, and multi-modal monitoring contracts are future work.
