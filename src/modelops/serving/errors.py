from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiErrorCode:
    INVALID_CSV = "INVALID_CSV"
    BATCH_REPORT_NOT_FOUND = "BATCH_REPORT_NOT_FOUND"
    MODEL_RELOAD_FAILED = "MODEL_RELOAD_FAILED"
    MODEL_NOT_READY = "MODEL_NOT_READY"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    PREDICTION_FAILED = "PREDICTION_FAILED"
    BATCH_PREDICTION_FAILED = "BATCH_PREDICTION_FAILED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"
    INVALID_CREDENTIAL = "INVALID_CREDENTIAL"
    AUTHORIZATION_FAILED = "AUTHORIZATION_FAILED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    RESOURCE_SCOPE_DENIED = "RESOURCE_SCOPE_DENIED"
    MODEL_VERSION_NOT_FOUND = "MODEL_VERSION_NOT_FOUND"
    MODEL_REGISTRY_UNAVAILABLE = "MODEL_REGISTRY_UNAVAILABLE"
    MODEL_ROLLBACK_FAILED = "MODEL_ROLLBACK_FAILED"
    MODEL_ALIAS_NOT_FOUND = "MODEL_ALIAS_NOT_FOUND"
    MODEL_PROMOTION_FAILED = "MODEL_PROMOTION_FAILED"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    BATCH_SIZE_EXCEEDED = "BATCH_SIZE_EXCEEDED"
    REQUEST_TIMEOUT = "REQUEST_TIMEOUT"
    JOB_NOT_FOUND = "JOB_NOT_FOUND"
    JOB_QUEUE_FULL = "JOB_QUEUE_FULL"
    JOB_CANCELLATION_FAILED = "JOB_CANCELLATION_FAILED"
    JOB_EXECUTION_FAILED = "JOB_EXECUTION_FAILED"
    JOB_STORE_UNAVAILABLE = "JOB_STORE_UNAVAILABLE"
    PROMOTION_POLICY_NOT_FOUND = "PROMOTION_POLICY_NOT_FOUND"
    PROMOTION_DECISION_NOT_FOUND = "PROMOTION_DECISION_NOT_FOUND"
    PROMOTION_DECISION_STALE = "PROMOTION_DECISION_STALE"
    PROMOTION_MANUAL_APPROVAL_REQUIRED = "PROMOTION_MANUAL_APPROVAL_REQUIRED"
    PROMOTION_EXECUTION_FAILED = "PROMOTION_EXECUTION_FAILED"
    IDENTITY_OPERATION_FAILED = "IDENTITY_OPERATION_FAILED"
    IDENTITY_NOT_FOUND = "IDENTITY_NOT_FOUND"
    FINAL_ADMIN_PROTECTION = "FINAL_ADMIN_PROTECTION"
    RELIABILITY_SLO_NOT_FOUND = "RELIABILITY_SLO_NOT_FOUND"
    RELIABILITY_UNAVAILABLE = "RELIABILITY_UNAVAILABLE"
    DEPLOYMENT_STATE_STALE = "DEPLOYMENT_STATE_STALE"
    ROLLBACK_BLOCKED = "ROLLBACK_BLOCKED"
    ROLLBACK_LOCK_CONFLICT = "ROLLBACK_LOCK_CONFLICT"
    ROLLBACK_APPROVAL_REQUIRED = "ROLLBACK_APPROVAL_REQUIRED"
    ROLLBACK_NOT_FOUND = "ROLLBACK_NOT_FOUND"
    RELEASE_NOT_FOUND = "RELEASE_NOT_FOUND"
    DEPLOYMENT_MAINTENANCE = "DEPLOYMENT_MAINTENANCE"


def _json_safe_error_context(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _json_safe_error_context(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe_error_context(item) for item in value]
    if isinstance(value, BaseException):
        return str(value)
    return value


def build_error_detail(
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, object]:
    return {
        "error_code": error_code,
        "message": message,
        "details": details or {},
    }


def api_error(
    status_code: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail=build_error_detail(
            error_code=error_code,
            message=message,
            details=details,
        ),
    )


async def validation_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    if isinstance(exc, RequestValidationError):
        errors = exc.errors()
    else:
        errors = [{"message": str(exc)}]

    return JSONResponse(
        status_code=422,
        content={
            "detail": build_error_detail(
                error_code=ApiErrorCode.VALIDATION_ERROR,
                message="Request validation failed.",
                details={
                    "errors": _json_safe_error_context(errors),
                },
            )
        },
    )


def invalid_csv_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code=ApiErrorCode.INVALID_CSV,
        message=message,
        details={"reason": message},
    )


def batch_report_not_found_error(batch_id: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.BATCH_REPORT_NOT_FOUND,
        message=f"Batch prediction report not found: {batch_id}",
        details={"batch_id": batch_id},
    )


def model_reload_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.MODEL_RELOAD_FAILED,
        message=message,
    )


def model_not_ready_error(reason: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        error_code=ApiErrorCode.MODEL_NOT_READY,
        message="Model serving path is not ready.",
        details={"reason": reason},
    )


def prediction_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.PREDICTION_FAILED,
        message=message,
    )


def batch_prediction_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.BATCH_PREDICTION_FAILED,
        message=message,
    )


def authentication_failed_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_401_UNAUTHORIZED,
        error_code=ApiErrorCode.AUTHENTICATION_FAILED,
        message="Missing or invalid API key.",
    )


def authentication_required_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_401_UNAUTHORIZED,
        error_code=ApiErrorCode.AUTHENTICATION_REQUIRED,
        message="An API credential is required.",
    )


def invalid_credential_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_401_UNAUTHORIZED,
        error_code=ApiErrorCode.INVALID_CREDENTIAL,
        message="The API credential is invalid or expired.",
    )


def authorization_failed_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_403_FORBIDDEN,
        error_code=ApiErrorCode.AUTHORIZATION_FAILED,
        message="Admin API key required.",
    )


def permission_denied_error(message: str = "Required permission is not assigned.") -> HTTPException:
    return api_error(
        status_code=status.HTTP_403_FORBIDDEN,
        error_code=ApiErrorCode.PERMISSION_DENIED,
        message=message,
    )


def rate_limit_exceeded_error(limit: int, window_seconds: int) -> HTTPException:
    return api_error(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        error_code=ApiErrorCode.RATE_LIMIT_EXCEEDED,
        message=(
            f"Rate limit exceeded. Try again later. "
            f"Limit: {limit} requests per {window_seconds} seconds."
        ),
        details={"limit": limit, "window_seconds": window_seconds},
    )


def payload_too_large_error(message: str, limit_bytes: int | None = None) -> HTTPException:
    details: dict[str, Any] = {}
    if limit_bytes is not None:
        details["limit_bytes"] = limit_bytes

    return api_error(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        error_code=ApiErrorCode.PAYLOAD_TOO_LARGE,
        message=message,
        details=details,
    )


def batch_size_exceeded_error(row_count: int, max_rows: int) -> HTTPException:
    return api_error(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        error_code=ApiErrorCode.BATCH_SIZE_EXCEEDED,
        message=f"Batch size exceeds the configured limit of {max_rows} rows.",
        details={"row_count": row_count, "max_rows": max_rows},
    )


def request_timeout_detail(timeout_seconds: float) -> dict[str, object]:
    return build_error_detail(
        error_code=ApiErrorCode.REQUEST_TIMEOUT,
        message="Request exceeded the configured timeout.",
        details={"timeout_seconds": timeout_seconds},
    )


def model_version_not_found_error(model_name: str, version: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.MODEL_VERSION_NOT_FOUND,
        message=f"Model version not found: {model_name} version {version}",
        details={"model_name": model_name, "version": version},
    )


def model_alias_not_found_error(model_name: str, alias: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.MODEL_ALIAS_NOT_FOUND,
        message=f"Model alias not found: {model_name} alias {alias}",
        details={"model_name": model_name, "alias": alias},
    )


def model_registry_unavailable_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        error_code=ApiErrorCode.MODEL_REGISTRY_UNAVAILABLE,
        message=message,
    )


def model_rollback_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.MODEL_ROLLBACK_FAILED,
        message=message,
    )


def model_promotion_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.MODEL_PROMOTION_FAILED,
        message=message,
    )


def job_not_found_error(job_id: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.JOB_NOT_FOUND,
        message="Background job was not found.",
        details={"job_id": job_id},
    )


def job_queue_full_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        error_code=ApiErrorCode.JOB_QUEUE_FULL,
        message="Background job queue is full. Try again later.",
    )


def job_cancellation_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_409_CONFLICT,
        error_code=ApiErrorCode.JOB_CANCELLATION_FAILED,
        message=message,
    )


def job_execution_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code=ApiErrorCode.JOB_EXECUTION_FAILED,
        message=message,
    )


def job_store_unavailable_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        error_code=ApiErrorCode.JOB_STORE_UNAVAILABLE,
        message="Background job store is unavailable.",
    )


def promotion_policy_not_found_error(policy_id: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.PROMOTION_POLICY_NOT_FOUND,
        message="Promotion policy was not found.",
        details={"policy_id": policy_id},
    )


def promotion_decision_not_found_error(decision_id: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.PROMOTION_DECISION_NOT_FOUND,
        message="Promotion decision was not found.",
        details={"decision_id": decision_id},
    )


def promotion_decision_stale_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_409_CONFLICT,
        error_code=ApiErrorCode.PROMOTION_DECISION_STALE,
        message="Promotion decision is stale and must be evaluated again.",
    )


def promotion_manual_approval_required_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_403_FORBIDDEN,
        error_code=ApiErrorCode.PROMOTION_MANUAL_APPROVAL_REQUIRED,
        message=message,
    )


def promotion_execution_failed_error(message: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_409_CONFLICT,
        error_code=ApiErrorCode.PROMOTION_EXECUTION_FAILED,
        message=message,
    )


def reliability_slo_not_found_error(slo_id: str) -> HTTPException:
    return api_error(
        status_code=status.HTTP_404_NOT_FOUND,
        error_code=ApiErrorCode.RELIABILITY_SLO_NOT_FOUND,
        message="Reliability objective was not found.",
        details={"slo_id": slo_id},
    )
