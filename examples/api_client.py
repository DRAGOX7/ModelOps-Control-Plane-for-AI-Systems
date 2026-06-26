from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", os.getenv("MODELOPS_API_KEY", "change-me-api-key"))

SAMPLE_FEATURES: dict[str, float] = {
    "mean radius": 17.99,
    "mean texture": 10.38,
    "mean perimeter": 122.8,
    "mean area": 1001.0,
    "mean smoothness": 0.1184,
    "mean compactness": 0.2776,
    "mean concavity": 0.3001,
    "mean concave points": 0.1471,
    "mean symmetry": 0.2419,
    "mean fractal dimension": 0.07871,
    "radius error": 1.095,
    "texture error": 0.9053,
    "perimeter error": 8.589,
    "area error": 153.4,
    "smoothness error": 0.006399,
    "compactness error": 0.04904,
    "concavity error": 0.05373,
    "concave points error": 0.01587,
    "symmetry error": 0.03003,
    "fractal dimension error": 0.006193,
    "worst radius": 25.38,
    "worst texture": 17.33,
    "worst perimeter": 184.6,
    "worst area": 2019.0,
    "worst smoothness": 0.1622,
    "worst compactness": 0.6656,
    "worst concavity": 0.7119,
    "worst concave points": 0.2654,
    "worst symmetry": 0.4601,
    "worst fractal dimension": 0.1189,
}


def _request(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if api_key is not None:
        headers["X-API-Key"] = api_key

    request = Request(
        f"{BASE_URL}{path}",
        data=payload,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=30) as response:
            response_body = response.read().decode("utf-8")
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8")
        raise RuntimeError(f"{method} {path} failed with {exc.code}: {error_body}") from exc

    if not response_body:
        return {}
    return json.loads(response_body)


def health() -> dict[str, Any]:
    return _request("GET", "/v1/health")


def metadata() -> dict[str, Any]:
    return _request("GET", "/v1/metadata")


def current_model() -> dict[str, Any]:
    return _request("GET", "/v1/models/current", api_key=API_KEY)


def list_model_versions() -> dict[str, Any]:
    return _request("GET", "/v1/models/versions", api_key=API_KEY)


def predict(features: dict[str, float] | None = None) -> dict[str, Any]:
    return _request(
        "POST",
        "/v1/predictions",
        body=features or SAMPLE_FEATURES,
        api_key=API_KEY,
    )


def batch_predict(records: list[dict[str, float]] | None = None) -> dict[str, Any]:
    return _request(
        "POST",
        "/v1/predictions/batch",
        body={"records": records or [SAMPLE_FEATURES, SAMPLE_FEATURES]},
        api_key=API_KEY,
    )


def main() -> None:
    results = {
        "health": health(),
        "metadata": metadata(),
        "current_model": current_model(),
        "model_versions": list_model_versions(),
        "prediction": predict(),
        "batch_prediction": batch_predict(),
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
