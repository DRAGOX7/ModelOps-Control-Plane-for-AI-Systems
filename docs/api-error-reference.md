# API Error Reference

The API returns standardized JSON errors with this shape:

```json
{
  "detail": {
    "error_code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": {}
  }
}
```

## Current Error Codes

| Error code | HTTP status | Meaning | Common cause | Suggested fix |
| --- | --- | --- | --- | --- |
| `VALIDATION_ERROR` | 422 | Request body, path, query, or form input failed validation. | Missing feature field, wrong type, invalid rollback request body. | Check the OpenAPI schema and send all required fields using the expected types. |
| `AUTHENTICATION_FAILED` | 401 | A protected `/v1` endpoint did not receive a valid API key. | Missing `X-API-Key`, wrong key, or unset server key. | Send the local demo key or configure `MODELOPS_API_KEY` correctly. |
| `AUTHORIZATION_FAILED` | 403 | The caller is authenticated but not allowed to perform the action. | Regular API key used on an admin endpoint. | Use `MODELOPS_ADMIN_API_KEY` for admin-only routes. |
| `INVALID_CSV` | 400 | CSV upload could not be parsed into valid feature rows. | Empty CSV, missing required columns, or non-numeric feature values. | Use the canonical 30 feature columns and numeric values. |
| `BATCH_REPORT_NOT_FOUND` | 404 | Requested batch report does not exist. | Unknown `batch_id` or deleted local report file. | List batch history and retry with an existing batch ID. |
| `MODEL_RELOAD_FAILED` | 500 | The serving process could not reload the configured model. | MLflow alias missing, artifact unavailable, or model load failure. | Check MLflow, MinIO, and the configured model name/alias. |
| `PREDICTION_FAILED` | 500 | Single prediction failed after request validation. | Model is unavailable or inference raised an unexpected error. | Confirm the champion model is registered and reload the model. |
| `BATCH_PREDICTION_FAILED` | 500 | Batch prediction failed after request validation. | Model is unavailable, report writing failed, or inference raised an unexpected error. | Check API logs, model readiness, and report directory permissions. |
| `MODEL_VERSION_NOT_FOUND` | 404 | Requested MLflow model version was not found. | Rollback target version does not exist for the configured model. | Call `/v1/models/versions` and choose an existing version. |
| `MODEL_REGISTRY_UNAVAILABLE` | 503 | MLflow model registry could not be queried. | MLflow service is down or unreachable. | Check `MLFLOW_TRACKING_URI` and MLflow container logs. |
| `MODEL_ROLLBACK_FAILED` | 500 | Alias rollback failed while updating MLflow or reloading the model. | MLflow alias update failed or reload after rollback failed. | Check MLflow logs, target version, and API reload logs. |

Some product-planning names may appear in roadmap notes. The current emitted
registry and rollback names are `MODEL_REGISTRY_UNAVAILABLE` and
`MODEL_ROLLBACK_FAILED`, not `REGISTRY_UNAVAILABLE` or `ROLLBACK_FAILED`.
`MODEL_NOT_READY` is not currently emitted as a distinct code; model readiness
failures are surfaced through prediction or reload failures.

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
