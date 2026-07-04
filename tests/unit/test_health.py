import logging

import pytest
from fastapi.testclient import TestClient

from modelops.serving.app import app, create_app


def test_health_endpoint_returns_ok() -> None:
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_metadata_endpoint_returns_modelops_metadata() -> None:
    client = TestClient(app)

    response = client.get("/metadata")

    assert response.status_code == 200

    body = response.json()

    assert body["app_name"] == "modelops-control-plane"
    assert body["environment"] == "local"
    assert body["model_name"] == "baseline-classifier"
    assert body["model_alias"] == "champion"


def test_app_lifespan_logs_startup_and_shutdown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="modelops.serving.app"):
        with TestClient(create_app()) as client:
            assert client.get("/health").status_code == 200

    assert "application startup started" in caplog.text
    assert "application startup complete" in caplog.text
    assert "application shutdown started" in caplog.text
    assert "application shutdown complete" in caplog.text
