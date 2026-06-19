from fastapi.testclient import TestClient

from modelops.serving.app import app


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
