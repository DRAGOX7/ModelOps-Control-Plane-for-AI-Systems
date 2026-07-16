from functools import lru_cache
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from modelops.deployment.validation import validate_operational_path
from modelops.security.secrets import SecretService


class Settings(BaseSettings):
    app_name: str = "modelops-control-plane"
    app_env: str = "local"
    # Local Docker Compose bind default; production deployments should override this.
    app_host: str = "0.0.0.0"  # nosec B104
    app_port: int = 8000
    log_level: str = "INFO"
    modelops_environment: str = "development"
    modelops_log_format: str = "json"
    modelops_trace_context_enabled: bool = True
    modelops_prometheus_url: str = "http://localhost:9090"
    modelops_alertmanager_url: str = "http://localhost:9093"
    modelops_loki_url: str = "http://localhost:3100"
    modelops_reliability_query_timeout_seconds: float = 5.0
    modelops_slo_min_requests: int = 20
    modelops_slo_api_availability_target: float = 0.995
    modelops_slo_prediction_availability_target: float = 0.99
    modelops_slo_job_success_target: float = 0.99
    modelops_slo_promotion_success_target: float = 0.99
    modelops_slo_api_latency_p95_seconds: float = 0.5
    modelops_slo_prediction_latency_p95_seconds: float = 1.0

    mlflow_tracking_uri: str = "http://localhost:5000"
    mlflow_s3_endpoint_url: str = "http://localhost:9000"

    aws_access_key_id: str = "modelops"
    aws_secret_access_key: str = "modelops123"
    aws_default_region: str = "us-east-1"
    aws_access_key_id_file: str | None = None
    aws_secret_access_key_file: str | None = None

    model_name: str = "baseline-classifier"
    model_alias: str = "champion"

    modelops_api_key: str | None = None
    modelops_admin_api_key: str | None = None
    modelops_api_key_file: str | None = None
    modelops_admin_api_key_file: str | None = None
    modelops_state_database_password: str | None = None
    modelops_state_database_password_file: str | None = None
    modelops_auth_mode: str = "legacy"
    modelops_identity_bootstrap_mode: bool = False
    modelops_enforce_promotion_separation_of_duties: bool = True

    modelops_rate_limit_enabled: bool = True
    modelops_rate_limit_requests: int = 60
    modelops_rate_limit_window_seconds: int = 60
    modelops_max_batch_rows: int = 1000
    modelops_max_csv_upload_bytes: int = 1_048_576
    modelops_max_json_body_bytes: int = 1_048_576
    modelops_request_timeout_seconds: int = 30
    modelops_audit_log_enabled: bool = True
    modelops_audit_log_path: str = "reports/audit/audit-log.jsonl"
    modelops_audit_log_max_bytes: int = 5_242_880
    modelops_audit_log_backup_count: int = 5
    modelops_drift_psi_threshold_low: float = 0.1
    modelops_drift_psi_threshold_high: float = 0.25
    modelops_drift_ks_p_value_threshold: float = 0.05
    modelops_drift_min_records: int = 20
    modelops_rag_max_question_characters: int = 4000
    modelops_rag_default_top_k: int = 2
    modelops_rag_max_top_k: int = 5
    modelops_rag_max_context_characters: int = 8000
    modelops_rag_prompt_version: str = "1.0.0"
    modelops_job_store_path: str = "reports/jobs/jobs.sqlite3"
    modelops_job_max_workers: int = 2
    modelops_job_queue_capacity: int = 100
    modelops_job_retention_days: int = 30
    modelops_job_shutdown_grace_seconds: int = 30
    modelops_state_backend: str = "sqlite"
    modelops_state_database_url: str | None = None
    modelops_instance_id: str = "modelops-local"
    modelops_job_lease_seconds: int = 60
    modelops_job_heartbeat_seconds: int = 15
    modelops_job_poll_interval_seconds: float = 1.0
    modelops_coordination_lock_timeout_seconds: int = 10
    modelops_promotion_lock_seconds: int = 60
    modelops_state_pool_min_size: int = 1
    modelops_state_pool_max_size: int = 5
    modelops_state_pool_acquire_timeout_seconds: float = 5.0
    modelops_artifact_bucket: str = "mlflow-artifacts"
    modelops_artifact_max_bytes: int = 1_048_576
    modelops_promotion_policy_id: str = "tabular-classifier-v1"
    modelops_promotion_min_accuracy: float = 0.90
    modelops_promotion_min_precision: float = 0.90
    modelops_promotion_min_recall: float = 0.90
    modelops_promotion_min_f1: float = 0.90
    modelops_promotion_max_f1_regression: float = 0.02
    modelops_promotion_require_signature: bool = True
    modelops_promotion_require_smoke_test: bool = True
    modelops_promotion_require_manual_approval_for_champion: bool = True
    modelops_promotion_block_on_high_drift: bool = True
    modelops_promotion_store_path: str = "reports/promotions/decisions.sqlite3"
    modelops_promotion_separation_of_duties: bool = True

    modelops_deployment_environment: str = "staging"
    modelops_release_store_path: str = "reports/deployments/releases.sqlite3"
    modelops_rollback_lock_seconds: int = 600
    modelops_rollback_step_timeout_seconds: int = 120
    modelops_rollback_require_backup: bool = True
    modelops_rollback_require_signature: bool = True
    modelops_enforce_deployment_rollback_approval: bool = True
    modelops_maintenance_mode_file: str = "reports/deployments/maintenance.flag"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def validate_production_safety_settings(self) -> "Settings":
        secret_service = SecretService()
        self.aws_access_key_id = (
            secret_service.resolve(
                "AWS_ACCESS_KEY_ID",
                direct_env_name="AWS_ACCESS_KEY_ID",
                file_env_name="AWS_ACCESS_KEY_ID_FILE",
                file_path=self.aws_access_key_id_file,
                direct_value=self.aws_access_key_id,
                direct_explicit="aws_access_key_id" in self.model_fields_set,
                default="modelops",
                required=True,
            )
            or ""
        )
        self.aws_secret_access_key = (
            secret_service.resolve(
                "AWS_SECRET_ACCESS_KEY",
                direct_env_name="AWS_SECRET_ACCESS_KEY",
                file_env_name="AWS_SECRET_ACCESS_KEY_FILE",
                file_path=self.aws_secret_access_key_file,
                direct_value=self.aws_secret_access_key,
                direct_explicit="aws_secret_access_key" in self.model_fields_set,
                default="modelops123",
                required=True,
            )
            or ""
        )
        self.modelops_api_key = secret_service.resolve(
            "MODELOPS_API_KEY",
            direct_env_name="MODELOPS_API_KEY",
            file_env_name="MODELOPS_API_KEY_FILE",
            file_path=self.modelops_api_key_file,
            direct_value=self.modelops_api_key,
            direct_explicit="modelops_api_key" in self.model_fields_set,
        )
        self.modelops_admin_api_key = secret_service.resolve(
            "MODELOPS_ADMIN_API_KEY",
            direct_env_name="MODELOPS_ADMIN_API_KEY",
            file_env_name="MODELOPS_ADMIN_API_KEY_FILE",
            file_path=self.modelops_admin_api_key_file,
            direct_value=self.modelops_admin_api_key,
            direct_explicit="modelops_admin_api_key" in self.model_fields_set,
        )
        state_database_password = secret_service.resolve(
            "MODELOPS_STATE_DATABASE_PASSWORD",
            direct_env_name="MODELOPS_STATE_DATABASE_PASSWORD",
            file_env_name="MODELOPS_STATE_DATABASE_PASSWORD_FILE",
            file_path=self.modelops_state_database_password_file,
            direct_value=self.modelops_state_database_password,
            direct_explicit="modelops_state_database_password" in self.model_fields_set,
        )
        if state_database_password and self.modelops_state_database_url:
            self.modelops_state_database_url = _add_database_password(
                self.modelops_state_database_url,
                state_database_password,
            )

        positive_integer_limits = {
            "MODELOPS_RATE_LIMIT_REQUESTS": self.modelops_rate_limit_requests,
            "MODELOPS_RATE_LIMIT_WINDOW_SECONDS": self.modelops_rate_limit_window_seconds,
            "MODELOPS_MAX_BATCH_ROWS": self.modelops_max_batch_rows,
            "MODELOPS_MAX_CSV_UPLOAD_BYTES": self.modelops_max_csv_upload_bytes,
            "MODELOPS_MAX_JSON_BODY_BYTES": self.modelops_max_json_body_bytes,
            "MODELOPS_REQUEST_TIMEOUT_SECONDS": self.modelops_request_timeout_seconds,
            "MODELOPS_AUDIT_LOG_MAX_BYTES": self.modelops_audit_log_max_bytes,
            "MODELOPS_DRIFT_MIN_RECORDS": self.modelops_drift_min_records,
            "MODELOPS_RAG_MAX_QUESTION_CHARACTERS": self.modelops_rag_max_question_characters,
            "MODELOPS_RAG_DEFAULT_TOP_K": self.modelops_rag_default_top_k,
            "MODELOPS_RAG_MAX_TOP_K": self.modelops_rag_max_top_k,
            "MODELOPS_RAG_MAX_CONTEXT_CHARACTERS": self.modelops_rag_max_context_characters,
            "MODELOPS_JOB_MAX_WORKERS": self.modelops_job_max_workers,
            "MODELOPS_JOB_QUEUE_CAPACITY": self.modelops_job_queue_capacity,
            "MODELOPS_JOB_RETENTION_DAYS": self.modelops_job_retention_days,
            "MODELOPS_JOB_SHUTDOWN_GRACE_SECONDS": self.modelops_job_shutdown_grace_seconds,
        }
        for variable_name, limit_value in positive_integer_limits.items():
            if limit_value <= 0:
                raise ValueError(
                    f"{variable_name} is invalid: received {limit_value}; "
                    "expected value must be > 0."
                )

        if self.modelops_drift_psi_threshold_low < 0:
            raise ValueError(
                "MODELOPS_DRIFT_PSI_THRESHOLD_LOW is invalid: "
                f"received {self.modelops_drift_psi_threshold_low}; expected value must be >= 0."
            )

        if self.modelops_drift_psi_threshold_high <= self.modelops_drift_psi_threshold_low:
            raise ValueError(
                "MODELOPS_DRIFT_PSI_THRESHOLD_HIGH is invalid: "
                f"received {self.modelops_drift_psi_threshold_high}; expected value must be > "
                f"MODELOPS_DRIFT_PSI_THRESHOLD_LOW ({self.modelops_drift_psi_threshold_low})."
            )

        if not 0 < self.modelops_drift_ks_p_value_threshold <= 1:
            raise ValueError(
                "MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD is invalid: "
                f"received {self.modelops_drift_ks_p_value_threshold}; "
                "expected value must be > 0 and <= 1."
            )

        if self.modelops_audit_log_enabled and not self.modelops_audit_log_path.strip():
            raise ValueError(
                "MODELOPS_AUDIT_LOG_PATH is invalid: must not be empty when "
                "MODELOPS_AUDIT_LOG_ENABLED is true."
            )

        if self.modelops_rag_default_top_k > self.modelops_rag_max_top_k:
            raise ValueError(
                "MODELOPS_RAG_DEFAULT_TOP_K is invalid: received "
                f"{self.modelops_rag_default_top_k}; expected value to be <= "
                f"MODELOPS_RAG_MAX_TOP_K ({self.modelops_rag_max_top_k})."
            )

        if not self.modelops_rag_prompt_version.strip():
            raise ValueError("MODELOPS_RAG_PROMPT_VERSION is invalid: must not be empty.")

        if not self.modelops_job_store_path.strip():
            raise ValueError("MODELOPS_JOB_STORE_PATH is invalid: must not be empty.")

        if self.modelops_state_backend not in {"sqlite", "postgres"}:
            raise ValueError(
                "MODELOPS_STATE_BACKEND is invalid: expected one of sqlite or postgres."
            )
        if self.modelops_state_backend == "postgres" and not (
            self.modelops_state_database_url and self.modelops_state_database_url.strip()
        ):
            raise ValueError(
                "MODELOPS_STATE_DATABASE_URL is required when MODELOPS_STATE_BACKEND is postgres."
            )
        if not self.modelops_instance_id.strip():
            raise ValueError("MODELOPS_INSTANCE_ID is invalid: must not be empty.")
        if self.modelops_auth_mode not in {"legacy", "hybrid", "identity"}:
            raise ValueError(
                "MODELOPS_AUTH_MODE is invalid: expected one of legacy, hybrid, or identity."
            )
        if self.modelops_job_lease_seconds <= self.modelops_job_heartbeat_seconds:
            raise ValueError(
                "MODELOPS_JOB_LEASE_SECONDS is invalid: expected to be greater than "
                "MODELOPS_JOB_HEARTBEAT_SECONDS."
            )
        for operational_name, operational_value in {
            "MODELOPS_JOB_LEASE_SECONDS": self.modelops_job_lease_seconds,
            "MODELOPS_JOB_HEARTBEAT_SECONDS": self.modelops_job_heartbeat_seconds,
            "MODELOPS_COORDINATION_LOCK_TIMEOUT_SECONDS": (
                self.modelops_coordination_lock_timeout_seconds
            ),
            "MODELOPS_PROMOTION_LOCK_SECONDS": self.modelops_promotion_lock_seconds,
            "MODELOPS_STATE_POOL_MIN_SIZE": self.modelops_state_pool_min_size,
            "MODELOPS_STATE_POOL_MAX_SIZE": self.modelops_state_pool_max_size,
            "MODELOPS_ARTIFACT_MAX_BYTES": self.modelops_artifact_max_bytes,
        }.items():
            if operational_value <= 0:
                raise ValueError(f"{operational_name} is invalid: expected value must be > 0.")
        if self.modelops_state_pool_max_size < self.modelops_state_pool_min_size:
            raise ValueError(
                "MODELOPS_STATE_POOL_MAX_SIZE is invalid: expected to be >= "
                "MODELOPS_STATE_POOL_MIN_SIZE."
            )
        if self.modelops_job_poll_interval_seconds <= 0:
            raise ValueError("MODELOPS_JOB_POLL_INTERVAL_SECONDS is invalid: expected > 0.")
        if self.modelops_state_pool_acquire_timeout_seconds <= 0:
            raise ValueError(
                "MODELOPS_STATE_POOL_ACQUIRE_TIMEOUT_SECONDS is invalid: expected > 0."
            )
        if not self.modelops_artifact_bucket.strip():
            raise ValueError("MODELOPS_ARTIFACT_BUCKET is invalid: must not be empty.")

        if self.modelops_log_format not in {"json", "text"}:
            raise ValueError("MODELOPS_LOG_FORMAT is invalid: expected json or text.")
        if not self.modelops_environment.strip():
            raise ValueError("MODELOPS_ENVIRONMENT is invalid: must not be empty.")
        for reliability_name, reliability_value in {
            "MODELOPS_RELIABILITY_QUERY_TIMEOUT_SECONDS": (
                self.modelops_reliability_query_timeout_seconds
            ),
            "MODELOPS_SLO_API_LATENCY_P95_SECONDS": self.modelops_slo_api_latency_p95_seconds,
            "MODELOPS_SLO_PREDICTION_LATENCY_P95_SECONDS": (
                self.modelops_slo_prediction_latency_p95_seconds
            ),
        }.items():
            if reliability_value <= 0:
                raise ValueError(f"{reliability_name} is invalid: expected value must be > 0.")
        if self.modelops_slo_min_requests <= 0:
            raise ValueError("MODELOPS_SLO_MIN_REQUESTS is invalid: expected value must be > 0.")
        for target_name, target_value in {
            "MODELOPS_SLO_API_AVAILABILITY_TARGET": self.modelops_slo_api_availability_target,
            "MODELOPS_SLO_PREDICTION_AVAILABILITY_TARGET": (
                self.modelops_slo_prediction_availability_target
            ),
            "MODELOPS_SLO_JOB_SUCCESS_TARGET": self.modelops_slo_job_success_target,
            "MODELOPS_SLO_PROMOTION_SUCCESS_TARGET": self.modelops_slo_promotion_success_target,
        }.items():
            if not 0 < target_value <= 1:
                raise ValueError(f"{target_name} is invalid: expected value between 0 and 1.")
        for url_name, url_value in {
            "MODELOPS_PROMETHEUS_URL": self.modelops_prometheus_url,
            "MODELOPS_ALERTMANAGER_URL": self.modelops_alertmanager_url,
            "MODELOPS_LOKI_URL": self.modelops_loki_url,
        }.items():
            if not url_value.strip() or "://" not in url_value:
                raise ValueError(f"{url_name} is invalid: expected a nonblank URL.")

        promotion_thresholds = {
            "MODELOPS_PROMOTION_MIN_ACCURACY": self.modelops_promotion_min_accuracy,
            "MODELOPS_PROMOTION_MIN_PRECISION": self.modelops_promotion_min_precision,
            "MODELOPS_PROMOTION_MIN_RECALL": self.modelops_promotion_min_recall,
            "MODELOPS_PROMOTION_MIN_F1": self.modelops_promotion_min_f1,
        }
        for variable_name, threshold in promotion_thresholds.items():
            if not 0 <= threshold <= 1:
                raise ValueError(
                    f"{variable_name} is invalid: received {threshold}; "
                    "expected value between 0 and 1."
                )

        if self.modelops_promotion_max_f1_regression < 0:
            raise ValueError(
                "MODELOPS_PROMOTION_MAX_F1_REGRESSION is invalid: expected value >= 0."
            )
        if not self.modelops_promotion_policy_id.strip():
            raise ValueError("MODELOPS_PROMOTION_POLICY_ID is invalid: must not be empty.")
        if not self.modelops_promotion_store_path.strip():
            raise ValueError("MODELOPS_PROMOTION_STORE_PATH is invalid: must not be empty.")
        if (
            self.modelops_promotion_separation_of_duties
            and not self.modelops_promotion_require_manual_approval_for_champion
        ):
            raise ValueError(
                "MODELOPS_PROMOTION_SEPARATION_OF_DUTIES is incompatible with disabled "
                "MODELOPS_PROMOTION_REQUIRE_MANUAL_APPROVAL_FOR_CHAMPION."
            )

        if self.modelops_audit_log_backup_count < 1:
            raise ValueError(
                "MODELOPS_AUDIT_LOG_BACKUP_COUNT is invalid: "
                f"received {self.modelops_audit_log_backup_count}; expected value must be >= 1."
            )

        for variable_name, path_value in {
            "MODELOPS_RELEASE_STORE_PATH": self.modelops_release_store_path,
            "MODELOPS_MAINTENANCE_MODE_FILE": self.modelops_maintenance_mode_file,
        }.items():
            validate_operational_path(variable_name, path_value)
        if not self.modelops_deployment_environment.strip():
            raise ValueError("MODELOPS_DEPLOYMENT_ENVIRONMENT is invalid: must not be empty.")
        for variable_name, value in {
            "MODELOPS_ROLLBACK_LOCK_SECONDS": self.modelops_rollback_lock_seconds,
            "MODELOPS_ROLLBACK_STEP_TIMEOUT_SECONDS": self.modelops_rollback_step_timeout_seconds,
        }.items():
            if value <= 0:
                raise ValueError(f"{variable_name} is invalid: expected value must be > 0.")

        blank_key_variables = {
            "MODELOPS_API_KEY": self.modelops_api_key,
            "MODELOPS_ADMIN_API_KEY": self.modelops_admin_api_key,
        }
        for variable_name, key_value in blank_key_variables.items():
            if key_value is not None and not key_value.strip():
                raise ValueError(f"{variable_name} is invalid: missing or empty API key.")

        return self


def _add_database_password(database_url: str, password: str) -> str:
    """Add a file-backed database password without logging or exposing it."""

    parsed = urlsplit(database_url)
    if not parsed.username:
        raise ValueError(
            "MODELOPS_STATE_DATABASE_URL is invalid: a username is required when "
            "MODELOPS_STATE_DATABASE_PASSWORD is configured."
        )
    if parsed.password is not None:
        raise ValueError(
            "MODELOPS_STATE_DATABASE_URL conflicts with "
            "MODELOPS_STATE_DATABASE_PASSWORD; use only one password source."
        )
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    netloc = f"{quote(parsed.username, safe='')}:{quote(password, safe='')}@{host}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


@lru_cache
def get_settings() -> Settings:
    return Settings()
