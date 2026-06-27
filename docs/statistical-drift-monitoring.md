# Statistical Drift Monitoring

ModelOps Control Plane includes a local statistical drift report for recent
inference records compared with the training reference dataset.

The report is available at:

```text
GET /v1/monitoring/drift/report
```

The endpoint requires the regular API key.

## Methods

### Population Stability Index

Population Stability Index, or PSI, compares the distribution of a numeric
feature in the reference dataset with the distribution observed in recent
inference records.

Local thresholds:

| PSI | Severity |
| ---: | --- |
| `< 0.1` | no significant drift |
| `0.1` to `< 0.25` | medium drift |
| `>= 0.25` | high drift |

### Kolmogorov-Smirnov Test

When SciPy is available, the report also includes the two-sample KS statistic
and p-value for numeric features.

The local default treats `p_value < 0.05` as possible distribution shift. KS is
used as an additional signal. If SciPy is unavailable in a runtime, the report
falls back to PSI plus relative mean difference and returns `null` KS values.

### Relative Mean Difference

The previous relative mean difference metric is retained as a lightweight
secondary signal. It helps keep the report interpretable for obvious mean
shifts, but PSI is the primary severity driver.

## Configuration

Defaults:

```text
MODELOPS_DRIFT_PSI_THRESHOLD_LOW=0.1
MODELOPS_DRIFT_PSI_THRESHOLD_HIGH=0.25
MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD=0.05
MODELOPS_DRIFT_MIN_RECORDS=20
```

If fewer than `MODELOPS_DRIFT_MIN_RECORDS` inference records are available, the
report returns `insufficient_data=true` and does not claim a strong drift
conclusion.

## Report Fields

The drift report includes:

- method used
- reference dataset path
- inference record count
- checked feature count
- drifted feature count
- overall drift severity
- insufficient-data flag
- thresholds used
- top drifted features
- feature-level PSI
- feature-level KS statistic and p-value when available
- feature-level relative mean difference

## Demo Caveat

Local demo traffic often reuses a small number of hand-written examples. That
can make drift look artificial because the inference sample is tiny, repeated,
or intentionally different from the training distribution. Treat local drift
results as a contract and monitoring demonstration, not a production model
health decision.

## Production Improvements

Before using this as production drift monitoring, add:

- stable reference baseline versioning
- scheduled drift jobs
- alert thresholds validated against real traffic
- categorical feature handling if needed
- confidence intervals or bootstrap checks for small samples
- segment-level drift analysis
- feature importance weighting
- alert routing and incident runbooks
- storage for historical drift reports
