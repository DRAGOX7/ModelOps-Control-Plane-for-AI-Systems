import logging

import anyio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modelops.serving.errors import ApiErrorCode
from modelops.serving.timeout import install_request_timeout_middleware


def test_fast_request_succeeds() -> None:
    app = FastAPI()

    @app.get("/fast")
    async def fast() -> dict[str, str]:
        return {"status": "ok"}

    install_request_timeout_middleware(app, timeout_seconds=1)

    response = TestClient(app).get("/fast")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_slow_request_returns_504_with_standardized_error() -> None:
    app = FastAPI()

    @app.get("/slow")
    async def slow() -> dict[str, str]:
        await anyio.sleep(0.05)
        return {"status": "late"}

    install_request_timeout_middleware(app, timeout_seconds=0.001)

    response = TestClient(app).get("/slow")

    assert response.status_code == 504
    assert response.json()["detail"]["error_code"] == ApiErrorCode.REQUEST_TIMEOUT


def test_health_routes_are_excluded_from_timeout_middleware() -> None:
    app = FastAPI()

    @app.get("/v1/health/ready")
    async def ready() -> dict[str, str]:
        await anyio.sleep(0.02)
        return {"status": "ok"}

    install_request_timeout_middleware(app, timeout_seconds=0.001)

    response = TestClient(app).get("/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_timeout_log_does_not_include_api_key(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = FastAPI()

    @app.get("/slow")
    async def slow() -> dict[str, str]:
        await anyio.sleep(0.05)
        return {"status": "late"}

    install_request_timeout_middleware(app, timeout_seconds=0.001)

    with caplog.at_level(logging.WARNING, logger="modelops.serving.timeout"):
        response = TestClient(app).get("/slow", headers={"X-API-Key": "raw-secret-key"})

    assert response.status_code == 504
    assert "raw-secret-key" not in caplog.text
    assert "GET" in caplog.text
    assert "/slow" in caplog.text
