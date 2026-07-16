"""SLI population rules shared by application and evaluation code."""

from __future__ import annotations

EXPECTED_CLIENT_STATUSES = frozenset({400, 401, 403, 404, 409, 422})
EXCLUDED_PATHS = frozenset(
    {
        "/health",
        "/v1/health",
        "/v1/health/live",
        "/v1/health/ready",
        "/metrics",
        "/metrics/",
        "/docs",
        "/openapi.json",
        "/redoc",
    }
)


def is_excluded_endpoint(path: str) -> bool:
    return path in EXCLUDED_PATHS or path.startswith("/docs/")


def is_expected_client_status(status_code: int) -> bool:
    return status_code in EXPECTED_CLIENT_STATUSES


def is_eligible_request(path: str, status_code: int) -> bool:
    """Return whether an HTTP response belongs to the API availability SLI."""

    if is_excluded_endpoint(path) or status_code == 429 or is_expected_client_status(status_code):
        return False
    return True


def is_successful_request(status_code: int) -> bool:
    return 200 <= status_code < 400


def percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction
