"""Validate two already-running API replicas without mutating model aliases."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any


def _request(
    base_url: str, path: str, *, method: str = "GET", body: dict[str, Any] | None = None
) -> dict[str, Any]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        method=method,
        headers={
            "X-API-Key": os.getenv("MODELOPS_API_KEY", "change-me-api-key"),
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


def _wait_ready(base_url: str) -> None:
    deadline = time.time() + 90
    while time.time() < deadline:
        try:
            _request(base_url, "/v1/health/ready")
            return
        except (OSError, urllib.error.HTTPError):
            time.sleep(2)
    raise RuntimeError(f"Replica did not become ready: {base_url}")


def main() -> int:
    replicas = [
        os.getenv("MODELOPS_REPLICA_A_URL", "http://localhost:8000"),
        os.getenv("MODELOPS_REPLICA_B_URL", "http://localhost:8001"),
    ]
    for replica in replicas:
        _wait_ready(replica)
    job_ids: list[str] = []
    payload = {
        "job_type": "deterministic_batch_inference",
        "payload": {"records": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]},
    }
    for index in range(4):
        response = _request(replicas[index % 2], "/v1/jobs", method="POST", body=payload)
        job_ids.append(str(response["job_id"]))
    deadline = time.time() + 90
    terminal: dict[str, str] = {}
    while len(terminal) < len(job_ids) and time.time() < deadline:
        for replica in replicas:
            try:
                jobs = _request(replica, "/v1/jobs?limit=200").get("jobs", [])
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    continue
                raise
            for job in jobs:
                job_id = str(job.get("job_id", ""))
                status = job.get("status")
                if job_id in job_ids and status in {"succeeded", "failed", "cancelled"}:
                    terminal[job_id] = str(status)
        time.sleep(2)
    if len(terminal) != len(job_ids) or any(status != "succeeded" for status in terminal.values()):
        raise RuntimeError(f"Replica job validation failed: {terminal}")
    if len(terminal) != len(set(job_ids)):
        raise RuntimeError("A job ID was executed more than once.")
    print(f"multi-replica job validation passed: {len(terminal)} jobs")
    print("promotion mutation was intentionally not exercised")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
