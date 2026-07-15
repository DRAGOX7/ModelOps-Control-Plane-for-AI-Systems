from __future__ import annotations

from typing import Any, cast

import pytest

from modelops.core.config import Settings


def build_settings(**overrides: Any) -> Settings:
    settings_factory = cast(Any, Settings)
    return cast(Settings, settings_factory(_env_file=None, **overrides))


def test_default_settings_are_valid() -> None:
    settings = build_settings()

    assert settings.modelops_rate_limit_requests == 60
    assert settings.modelops_request_timeout_seconds == 30
    assert settings.modelops_drift_psi_threshold_high > settings.modelops_drift_psi_threshold_low
    assert settings.modelops_rag_default_top_k <= settings.modelops_rag_max_top_k
    assert settings.modelops_promotion_policy_id == "tabular-classifier-v1"


@pytest.mark.parametrize(
    ("field_name", "value", "expected_variable"),
    [
        ("modelops_rate_limit_requests", 0, "MODELOPS_RATE_LIMIT_REQUESTS"),
        ("modelops_rate_limit_requests", -1, "MODELOPS_RATE_LIMIT_REQUESTS"),
        ("modelops_rate_limit_window_seconds", 0, "MODELOPS_RATE_LIMIT_WINDOW_SECONDS"),
        ("modelops_max_batch_rows", 0, "MODELOPS_MAX_BATCH_ROWS"),
        ("modelops_max_csv_upload_bytes", 0, "MODELOPS_MAX_CSV_UPLOAD_BYTES"),
        ("modelops_max_json_body_bytes", 0, "MODELOPS_MAX_JSON_BODY_BYTES"),
        ("modelops_audit_log_max_bytes", 0, "MODELOPS_AUDIT_LOG_MAX_BYTES"),
        ("modelops_drift_min_records", 0, "MODELOPS_DRIFT_MIN_RECORDS"),
        ("modelops_request_timeout_seconds", 0, "MODELOPS_REQUEST_TIMEOUT_SECONDS"),
        ("modelops_request_timeout_seconds", -1, "MODELOPS_REQUEST_TIMEOUT_SECONDS"),
        ("modelops_job_max_workers", 0, "MODELOPS_JOB_MAX_WORKERS"),
        ("modelops_job_queue_capacity", 0, "MODELOPS_JOB_QUEUE_CAPACITY"),
        ("modelops_job_retention_days", 0, "MODELOPS_JOB_RETENTION_DAYS"),
        (
            "modelops_job_shutdown_grace_seconds",
            0,
            "MODELOPS_JOB_SHUTDOWN_GRACE_SECONDS",
        ),
        (
            "modelops_rag_max_question_characters",
            0,
            "MODELOPS_RAG_MAX_QUESTION_CHARACTERS",
        ),
        ("modelops_rag_default_top_k", 0, "MODELOPS_RAG_DEFAULT_TOP_K"),
        ("modelops_rag_max_top_k", 0, "MODELOPS_RAG_MAX_TOP_K"),
        (
            "modelops_rag_max_context_characters",
            0,
            "MODELOPS_RAG_MAX_CONTEXT_CHARACTERS",
        ),
    ],
)
def test_positive_integer_limits_must_be_greater_than_zero(
    field_name: str,
    value: int,
    expected_variable: str,
) -> None:
    with pytest.raises(ValueError, match=f"{expected_variable}.*received {value}.*must be > 0"):
        build_settings(**{field_name: value})


def test_negative_psi_low_threshold_fails() -> None:
    with pytest.raises(
        ValueError,
        match=r"MODELOPS_DRIFT_PSI_THRESHOLD_LOW.*received -0.1.*must be >= 0",
    ):
        build_settings(modelops_drift_psi_threshold_low=-0.1)


def test_psi_high_threshold_must_be_greater_than_low_threshold() -> None:
    with pytest.raises(
        ValueError,
        match=(
            r"MODELOPS_DRIFT_PSI_THRESHOLD_HIGH.*received 0.1.*must be > "
            r"MODELOPS_DRIFT_PSI_THRESHOLD_LOW \(0.1\)"
        ),
    ):
        build_settings(
            modelops_drift_psi_threshold_low=0.1,
            modelops_drift_psi_threshold_high=0.1,
        )


@pytest.mark.parametrize("value", [0, -0.1, 1.1])
def test_ks_p_value_threshold_must_be_between_zero_and_one(value: float) -> None:
    with pytest.raises(
        ValueError,
        match=r"MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD.*must be > 0 and <= 1",
    ):
        build_settings(modelops_drift_ks_p_value_threshold=value)


def test_audit_log_path_must_not_be_empty_when_audit_logging_is_enabled() -> None:
    with pytest.raises(
        ValueError,
        match=r"MODELOPS_AUDIT_LOG_PATH.*must not be empty when MODELOPS_AUDIT_LOG_ENABLED is true",
    ):
        build_settings(modelops_audit_log_enabled=True, modelops_audit_log_path="   ")


def test_audit_log_backup_count_must_be_at_least_one() -> None:
    with pytest.raises(
        ValueError,
        match=r"MODELOPS_AUDIT_LOG_BACKUP_COUNT.*received 0.*must be >= 1",
    ):
        build_settings(modelops_audit_log_backup_count=0)


def test_rag_default_top_k_must_not_exceed_maximum() -> None:
    with pytest.raises(ValueError, match="MODELOPS_RAG_DEFAULT_TOP_K is invalid"):
        build_settings(modelops_rag_default_top_k=6, modelops_rag_max_top_k=5)


def test_rag_prompt_version_must_not_be_empty() -> None:
    with pytest.raises(ValueError, match="MODELOPS_RAG_PROMPT_VERSION.*must not be empty"):
        build_settings(modelops_rag_prompt_version=" ")


@pytest.mark.parametrize(
    "field_name",
    ["modelops_api_key", "modelops_admin_api_key"],
)
def test_api_keys_must_not_be_empty_when_configured(field_name: str) -> None:
    assert build_settings(**{field_name: "configured-key"})

    with pytest.raises(ValueError) as exc_info:
        build_settings(**{field_name: "   "})

    error_message = str(exc_info.value)
    assert field_name.upper() in error_message
    assert "configured-key" not in error_message
    assert "input_value" not in error_message
    assert "input_type" not in error_message


def test_job_store_path_must_not_be_empty() -> None:
    with pytest.raises(ValueError, match="MODELOPS_JOB_STORE_PATH.*must not be empty"):
        build_settings(modelops_job_store_path=" ")


@pytest.mark.parametrize(
    "field_name",
    [
        "modelops_promotion_min_accuracy",
        "modelops_promotion_min_precision",
        "modelops_promotion_min_recall",
        "modelops_promotion_min_f1",
    ],
)
def test_promotion_metric_thresholds_are_bounded(field_name: str) -> None:
    with pytest.raises(ValueError, match="MODELOPS_PROMOTION_MIN_.*between 0 and 1"):
        build_settings(**{field_name: 1.1})


def test_promotion_regression_and_policy_settings_are_validated() -> None:
    with pytest.raises(ValueError, match="MODELOPS_PROMOTION_MAX_F1_REGRESSION"):
        build_settings(modelops_promotion_max_f1_regression=-0.01)
    with pytest.raises(ValueError, match="MODELOPS_PROMOTION_POLICY_ID"):
        build_settings(modelops_promotion_policy_id=" ")
    with pytest.raises(ValueError, match="MODELOPS_PROMOTION_STORE_PATH"):
        build_settings(modelops_promotion_store_path=" ")
    with pytest.raises(ValueError, match="incompatible"):
        build_settings(
            modelops_promotion_separation_of_duties=True,
            modelops_promotion_require_manual_approval_for_champion=False,
        )
