# API Error Reference

The API returns standardized JSON errors with this shape:

## Background Job Errors

| Code | HTTP | Meaning |
| --- | ---: | --- |
| `JOB_NOT_FOUND` | 404 | The requested job ID does not exist. |
| `JOB_QUEUE_FULL` | 429 | The bounded local queue cannot accept more work. |
| `JOB_CANCELLATION_FAILED` | 409 | The job is terminal or cannot transition. |
| `JOB_EXECUTION_FAILED` | 500 | A background handler failed. |
| `JOB_STORE_UNAVAILABLE` | 503 | The local SQLite job store could not be used. |

```json
{
  "detail": {
    "error_code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": {}
  }
}
```

### DEPLOYMENT_MAINTENANCE

| HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- |
| 503 | Mutable operations are paused during deployment maintenance. | A controlled rollback or configuration switch is active. | Poll liveness/readiness and retry after maintenance completes. |

### DEPLOYMENT_STATE_STALE

| HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- |
| 409 | The source release or fingerprint changed after planning. | Another deployment changed the environment. | Create a fresh plan from the current release. |

### ROLLBACK_BLOCKED

| HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- |
| 409 | Rollback preconditions are not satisfied. | Missing verified backup, image signature, or compatible schema. | Resolve the named precondition or require manual intervention. |

## Current Error Codes

| Error code | HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- | --- |
| `VALIDATION_ERROR` | 422 | Request body, path, query, or form input failed validation. | Missing feature field, wrong type, invalid rollback request body. | Check the OpenAPI schema and send all required fields using the expected types. |
| `AUTHENTICATION_FAILED` | 401 | A protected `/v1` endpoint did not receive a valid API key. | Missing `X-API-Key`, wrong key, or unset server key. | Send the local demo key or configure `MODELOPS_API_KEY` correctly. |
| `AUTHORIZATION_FAILED` | 403 | The caller is authenticated but not allowed to perform the action. | Regular API key used on an admin endpoint. | Use `MODELOPS_ADMIN_API_KEY` for admin-only routes. |
| `INVALID_CSV` | 400 | CSV upload could not be parsed into valid feature rows. | Empty CSV, missing required columns, or non-numeric feature values. | Use the canonical 30 feature columns and numeric values. |
| `BATCH_REPORT_NOT_FOUND` | 404 | Requested batch report does not exist. | Unknown `batch_id` or deleted local report file. | List batch history and retry with an existing batch ID. |
| `MODEL_RELOAD_FAILED` | 500 | The serving process could not reload the configured model. | MLflow alias missing, artifact unavailable, or model load failure. | Check MLflow, MinIO, and the configured model name/alias. |
| `MODEL_NOT_READY` | 503 | The model-serving path is not ready. | The champion model cannot be loaded from MLflow/artifact storage yet. | Check MLflow, MinIO, the champion alias, then reload or retry readiness. |
| `PREDICTION_FAILED` | 500 | Single prediction failed after request validation. | Model is unavailable or inference raised an unexpected error. | Confirm the champion model is registered and reload the model. |
| `BATCH_PREDICTION_FAILED` | 500 | Batch prediction failed after request validation. | Model is unavailable, report writing failed, or inference raised an unexpected error. | Check API logs, model readiness, and report directory permissions. |
| `MODEL_VERSION_NOT_FOUND` | 404 | Requested MLflow model version was not found. | Rollback target version or staging promotion target does not exist for the configured model. | Call `/v1/models/versions` and choose an existing version. |
| `MODEL_ALIAS_NOT_FOUND` | 404 | Requested MLflow model alias was not found. | Champion promotion was requested before a `staging` alias exists. | Promote a valid version to `staging` before promoting to `champion`. |
| `MODEL_REGISTRY_UNAVAILABLE` | 503 | MLflow model registry could not be queried. | MLflow service is down or unreachable. | Check `MLFLOW_TRACKING_URI` and MLflow container logs. |
| `MODEL_ROLLBACK_FAILED` | 500 | Alias rollback failed while updating MLflow or reloading the model. | MLflow alias update failed or reload after rollback failed. | Check MLflow logs, target version, and API reload logs. |
| `MODEL_PROMOTION_FAILED` | 500 | Alias promotion failed while updating MLflow or reloading the promoted champion. | MLflow alias update failed or reload after champion promotion failed. | Check MLflow logs, staging alias state, and API reload logs. |
| `RATE_LIMIT_EXCEEDED` | 429 | API key exceeded the configured in-process request rate. | Too many protected `/v1` requests in the rate-limit window. | Retry later or adjust local `MODELOPS_RATE_LIMIT_*` settings. |
| `PAYLOAD_TOO_LARGE` | 413 | Request body or CSV upload is larger than the configured limit. | Large JSON body, including streamed or chunked JSON, or CSV file. | Reduce payload size or adjust the local max-byte settings. |
| `BATCH_SIZE_EXCEEDED` | 413 | Batch request has more rows than allowed. | JSON or CSV batch exceeds `MODELOPS_MAX_BATCH_ROWS`. | Split the batch or raise the local row limit. |
| `REQUEST_TIMEOUT` | 504 | Request exceeded the configured execution timeout. | A protected API request ran longer than `MODELOPS_REQUEST_TIMEOUT_SECONDS`. | Retry later, reduce workload size, inspect API logs, or adjust the local timeout only after validating the workload. |
| `AUTHENTICATION_REQUIRED` | 401 | No identity credential was provided in identity mode. | Missing `X-API-Key`. | Supply a valid identity credential. |
| `INVALID_CREDENTIAL` | 401 | Identity credential format, secret, expiration, revocation, or principal state was invalid. | Malformed, expired, revoked, or disabled credential. | Rotate or issue a new credential. |
| `PERMISSION_DENIED` | 403 | The authenticated principal lacks the fixed permission. | Viewer attempted job creation or operator attempted identity administration. | Assign the least-privilege role required. |
| `RESOURCE_SCOPE_DENIED` | 403 | The principal lacks the requested resource scope. | Operator attempted to cancel another principal's job. | Operate on an owned resource or use an explicitly scoped administrator. |
| `FINAL_ADMIN_PROTECTION` | 409 | The operation would remove the final enabled administrator. | Disabling or removing the last administrator. | Create and verify a replacement administrator first. |

Some product-planning names may appear in roadmap notes. The current emitted
registry and rollback names are `MODEL_REGISTRY_UNAVAILABLE` and
`MODEL_ROLLBACK_FAILED`, not `REGISTRY_UNAVAILABLE` or `ROLLBACK_FAILED`.

## Example Responses

### VALIDATION_ERROR

```json
{
  "detail": {
    "error_code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": {
      "errors": []
    }
  }
}
```

### AUTHENTICATION_FAILED

```json
{
  "detail": {
    "error_code": "AUTHENTICATION_FAILED",
    "message": "Missing or invalid API key.",
    "details": {}
  }
}
```

### AUTHORIZATION_FAILED

```json
{
  "detail": {
    "error_code": "AUTHORIZATION_FAILED",
    "message": "Admin API key required.",
    "details": {}
  }
}
```

### INVALID_CSV

```json
{
  "detail": {
    "error_code": "INVALID_CSV",
    "message": "CSV is missing required feature columns: worst radius",
    "details": {}
  }
}
```

### BATCH_REPORT_NOT_FOUND

```json
{
  "detail": {
    "error_code": "BATCH_REPORT_NOT_FOUND",
    "message": "Batch report not found.",
    "details": {}
  }
}
```

### MODEL_RELOAD_FAILED

```json
{
  "detail": {
    "error_code": "MODEL_RELOAD_FAILED",
    "message": "Model reload failed.",
    "details": {}
  }
}
```

### MODEL_NOT_READY

```json
{
  "detail": {
    "error_code": "MODEL_NOT_READY",
    "message": "Model serving path is not ready.",
    "details": {
      "reason": "model unavailable"
    }
  }
}
```

### PREDICTION_FAILED

```json
{
  "detail": {
    "error_code": "PREDICTION_FAILED",
    "message": "Prediction failed.",
    "details": {}
  }
}
```

### BATCH_PREDICTION_FAILED

```json
{
  "detail": {
    "error_code": "BATCH_PREDICTION_FAILED",
    "message": "Batch prediction failed.",
    "details": {}
  }
}
```

### MODEL_VERSION_NOT_FOUND

```json
{
  "detail": {
    "error_code": "MODEL_VERSION_NOT_FOUND",
    "message": "Model version 99 was not found.",
    "details": {
      "target_version": "99"
    }
  }
}
```

### MODEL_REGISTRY_UNAVAILABLE

```json
{
  "detail": {
    "error_code": "MODEL_REGISTRY_UNAVAILABLE",
    "message": "Model registry is unavailable.",
    "details": {}
  }
}
```

### MODEL_ALIAS_NOT_FOUND

```json
{
  "detail": {
    "error_code": "MODEL_ALIAS_NOT_FOUND",
    "message": "Model alias not found: baseline-classifier alias staging",
    "details": {
      "model_name": "baseline-classifier",
      "alias": "staging"
    }
  }
}
```

### MODEL_ROLLBACK_FAILED

```json
{
  "detail": {
    "error_code": "MODEL_ROLLBACK_FAILED",
    "message": "Model rollback failed.",
    "details": {}
  }
}
```

### MODEL_PROMOTION_FAILED

```json
{
  "detail": {
    "error_code": "MODEL_PROMOTION_FAILED",
    "message": "Failed to promote staging to champion.",
    "details": {}
  }
}
```

### RATE_LIMIT_EXCEEDED

```json
{
  "detail": {
    "error_code": "RATE_LIMIT_EXCEEDED",
    "message": "Rate limit exceeded. Try again later. Limit: 60 requests per 60 seconds.",
    "details": {
      "limit": 60,
      "window_seconds": 60
    }
  }
}
```

### PAYLOAD_TOO_LARGE

```json
{
  "detail": {
    "error_code": "PAYLOAD_TOO_LARGE",
    "message": "JSON request body exceeds the configured size limit.",
    "details": {
      "limit_bytes": 1048576
    }
  }
}
```

### BATCH_SIZE_EXCEEDED

```json
{
  "detail": {
    "error_code": "BATCH_SIZE_EXCEEDED",
    "message": "Batch size exceeds the configured limit of 1000 rows.",
    "details": {
      "row_count": 1001,
      "max_rows": 1000
    }
  }
}
```

### REQUEST_TIMEOUT

```json
{
  "detail": {
    "error_code": "REQUEST_TIMEOUT",
    "message": "Request exceeded the configured timeout.",
    "details": {
      "timeout_seconds": 30
    }
  }
}
```

### RELIABILITY_SLO_NOT_FOUND

| HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- |
| 404 | The requested reliability SLO is not registered. | A client supplied an unknown `slo_id`. | List `/v1/reliability/slos` and use a returned identifier. |

```json
{
  "detail": {
    "error_code": "RELIABILITY_SLO_NOT_FOUND",
    "message": "Reliability SLO not found: api_availability",
    "details": {"slo_id": "api_availability"}
  }
}
```

### RELIABILITY_UNAVAILABLE

| HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- |
| 503 | Reliability data could not be evaluated. | Prometheus is unavailable or has no usable samples. | Check Prometheus readiness and treat the result as unavailable until data is restored. |

```json
{
  "detail": {
    "error_code": "RELIABILITY_UNAVAILABLE",
    "message": "Reliability data is currently unavailable.",
    "details": {}
  }
}
```

