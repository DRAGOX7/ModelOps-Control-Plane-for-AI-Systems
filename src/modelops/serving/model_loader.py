import os
from functools import lru_cache
from typing import Any

import mlflow
import mlflow.pyfunc

from modelops.core.config import get_settings


def configure_mlflow_serving_environment() -> None:
    settings = get_settings()

    os.environ.setdefault("MLFLOW_S3_ENDPOINT_URL", settings.mlflow_s3_endpoint_url)
    os.environ.setdefault("AWS_ACCESS_KEY_ID", settings.aws_access_key_id)
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", settings.aws_secret_access_key)
    os.environ.setdefault("AWS_DEFAULT_REGION", settings.aws_default_region)

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)


def get_champion_model_uri() -> str:
    settings = get_settings()
    return f"models:/{settings.model_name}@{settings.model_alias}"


@lru_cache
def load_champion_model() -> Any:
    configure_mlflow_serving_environment()
    model_uri = get_champion_model_uri()
    return mlflow.pyfunc.load_model(model_uri)


def clear_model_cache() -> None:
    load_champion_model.cache_clear()


def reload_champion_model() -> Any:
    clear_model_cache()
    return load_champion_model()
