from typing import cast

from fastapi import status

from modelops.serving.errors import (
    ApiErrorCode,
    batch_report_not_found_error,
    build_error_detail,
    invalid_csv_error,
)


def test_build_error_detail_uses_empty_details_by_default() -> None:
    detail = build_error_detail(
        error_code="TEST_ERROR",
        message="Something failed.",
    )

    assert detail == {
        "error_code": "TEST_ERROR",
        "message": "Something failed.",
        "details": {},
    }


def test_invalid_csv_error_returns_structured_http_exception() -> None:
    exception = invalid_csv_error("CSV file is empty.")
    detail = cast(dict[str, object], exception.detail)

    assert exception.status_code == status.HTTP_400_BAD_REQUEST
    assert detail == {
        "error_code": ApiErrorCode.INVALID_CSV,
        "message": "CSV file is empty.",
        "details": {
            "reason": "CSV file is empty.",
        },
    }


def test_batch_report_not_found_error_returns_structured_http_exception() -> None:
    exception = batch_report_not_found_error("missing-batch")
    detail = cast(dict[str, object], exception.detail)

    assert exception.status_code == status.HTTP_404_NOT_FOUND
    assert detail == {
        "error_code": ApiErrorCode.BATCH_REPORT_NOT_FOUND,
        "message": "Batch prediction report not found: missing-batch",
        "details": {
            "batch_id": "missing-batch",
        },
    }
