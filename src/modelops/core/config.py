from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "modelops-control-plane"
    app_env: str = "local"
    # Local Docker Compose bind default; production deployments should override this.
    app_host: str = "0.0.0.0"  # nosec B104
    app_port: int = 8000
    log_level: str = "INFO"

    mlflow_tracking_uri: str = "http://localhost:5000"
    mlflow_s3_endpoint_url: str = "http://localhost:9000"

    aws_access_key_id: str = "modelops"
    aws_secret_access_key: str = "modelops123"
    aws_default_region: str = "us-east-1"

    model_name: str = "baseline-classifier"
    model_alias: str = "champion"

    modelops_api_key: str | None = None
    modelops_admin_api_key: str | None = None

    modelops_rate_limit_enabled: bool = True
    modelops_rate_limit_requests: int = 60
    modelops_rate_limit_window_seconds: int = 60
    modelops_max_batch_rows: int = 1000
    modelops_max_csv_upload_bytes: int = 1_048_576
    modelops_max_json_body_bytes: int = 1_048_576
    modelops_audit_log_enabled: bool = True
    modelops_audit_log_path: str = "reports/audit/audit-log.jsonl"
    modelops_drift_psi_threshold_low: float = 0.1
    modelops_drift_psi_threshold_high: float = 0.25
    modelops_drift_ks_p_value_threshold: float = 0.05
    modelops_drift_min_records: int = 20

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
