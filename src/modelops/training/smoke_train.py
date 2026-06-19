import os
from pathlib import Path

import mlflow

from modelops.core.config import get_settings


def configure_mlflow_environment() -> None:
    settings = get_settings()

    os.environ.setdefault("MLFLOW_S3_ENDPOINT_URL", settings.mlflow_s3_endpoint_url)
    os.environ.setdefault("AWS_ACCESS_KEY_ID", settings.aws_access_key_id)
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", settings.aws_secret_access_key)
    os.environ.setdefault("AWS_DEFAULT_REGION", settings.aws_default_region)

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)


def main() -> None:
    configure_mlflow_environment()

    mlflow.set_experiment("modelops-smoke-test")

    report_path = Path("reports/evaluation/smoke_report.txt")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with mlflow.start_run(run_name="phase-2-smoke-run"):
        mlflow.log_param("phase", "phase-2")
        mlflow.log_param("model_type", "dummy")
        mlflow.log_param("purpose", "validate-mlflow-postgres-minio-stack")

        mlflow.log_metric("accuracy", 0.95)
        mlflow.log_metric("loss", 0.05)

        report_path.write_text(
            "MLflow smoke test completed successfully.\n",
            encoding="utf-8",
        )

        mlflow.log_artifact(str(report_path))


if __name__ == "__main__":
    main()
