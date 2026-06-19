import mlflow
from mlflow import MlflowClient


def register_and_promote_model(
    model_uri: str,
    registered_model_name: str,
    alias: str,
    run_id: str,
    metrics: dict[str, float],
) -> str:
    model_version = mlflow.register_model(
        model_uri=model_uri,
        name=registered_model_name,
        await_registration_for=120,
    )

    client = MlflowClient()

    client.set_model_version_tag(
        name=registered_model_name,
        version=model_version.version,
        key="source_run_id",
        value=run_id,
    )
    client.set_model_version_tag(
        name=registered_model_name,
        version=model_version.version,
        key="promotion_gate_passed",
        value="true",
    )

    for metric_name, metric_value in metrics.items():
        client.set_model_version_tag(
            name=registered_model_name,
            version=model_version.version,
            key=f"metric_{metric_name}",
            value=str(metric_value),
        )

    client.set_registered_model_alias(
        name=registered_model_name,
        alias=alias,
        version=model_version.version,
    )

    return str(model_version.version)
