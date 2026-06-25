from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiErrorCode:
    INVALID_CSV = "INVALID_CSV"
    BATCH_REPORT_NOT_FOUND = "BATCH_REPORT_NOT_FOUND"
    MODEL_RELOAD_FAILED = "MODEL_RELOAD_FAILED"
    PREDICTION_FAILED = "PREDICTION_FAILED"
    BATCH_PREDICTION_FAILED = "BATCH_PREDICTION_FAILED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    AUTHORIZATION_FAILED = "AUTHORIZATION_FAILED"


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
                    "errors": errors,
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


def authorization_failed_error() -> HTTPException:
    return api_error(
        status_code=status.HTTP_403_FORBIDDEN,
        error_code=ApiErrorCode.AUTHORIZATION_FAILED,
        message="Admin API key required.",
    )
