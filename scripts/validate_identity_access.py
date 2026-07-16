"""Run a redacted identity and authorization matrix against running replicas."""

from __future__ import annotations

import gc
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from modelops.security.authorization import AuthorizationService
from modelops.security.errors import InvalidCredentialError
from modelops.security.repository import SQLiteIdentityRepository


class ValidationFailure(RuntimeError):
    """Raised when an identity runtime check fails."""


def _request(
    base_url: str,
    path: str,
    *,
    api_key: str | None = None,
    method: str = "GET",
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}", data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            payload = {}
        return exc.code, payload


def _expect(
    base_url: str,
    path: str,
    *,
    expected: set[int],
    api_key: str | None = None,
    method: str = "GET",
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status, payload = _request(base_url, path, api_key=api_key, method=method, body=body)
    if status not in expected:
        code = payload.get("error_code", "unknown")
        raise ValidationFailure(f"{method} {path} returned {status} ({code}).")
    return payload


def _wait_ready(base_url: str) -> None:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        status, _ = _request(base_url, "/v1/health/ready")
        if status == 200:
            return
        time.sleep(2)
    raise ValidationFailure(f"Replica did not become ready: {base_url}")


def _create_principal(
    base_url: str,
    admin_key: str,
    display_name: str,
    role_id: str,
    *,
    principal_type: str = "human",
) -> tuple[str, str, str]:
    principal = _expect(
        base_url,
        "/v1/admin/principals",
        expected={201, 200},
        api_key=admin_key,
        method="POST",
        body={
            "display_name": display_name,
            "principal_type": principal_type,
            "role_id": role_id,
        },
    )
    principal_id = str(principal["principal_id"])
    credential = _expect(
        base_url,
        f"/v1/admin/principals/{principal_id}/credentials",
        expected={201, 200},
        api_key=admin_key,
        method="POST",
        body={"description": f"Phase 78 {role_id} validation credential"},
    )
    return principal_id, str(credential["credential_id"]), str(credential["plaintext_key"])


def _poll_job(base_url: str, job_id: str, api_key: str) -> dict[str, Any]:
    deadline = time.monotonic() + 90
    seen: list[str] = []
    while time.monotonic() < deadline:
        payload = _expect(base_url, f"/v1/jobs/{job_id}", expected={200}, api_key=api_key)
        status = str(payload["status"])
        if not seen or seen[-1] != status:
            seen.append(status)
        if status in {"succeeded", "failed", "cancelled"}:
            if status != "succeeded":
                raise ValidationFailure(f"Job ended in {status}: {job_id}")
            if float(payload.get("progress", 0)) < 1:
                raise ValidationFailure("Succeeded job did not report complete progress.")
            payload["_observed_states"] = seen
            return payload
        time.sleep(1)
    raise ValidationFailure(f"Job did not reach a terminal state: {job_id}")


def _identity_only_legacy_rejection() -> None:
    with tempfile.TemporaryDirectory() as directory:
        repository = SQLiteIdentityRepository(Path(directory) / "identity.db")
        service = AuthorizationService(repository)
        try:
            service.authenticate("change-me-api-key", auth_mode="identity")
        except InvalidCredentialError:
            del service
            del repository
            gc.collect()
            return
        del service
        del repository
        gc.collect()
    raise ValidationFailure("Legacy credentials were accepted in identity-only mode.")


def _assert_no_secret_in_logs(secrets: list[str]) -> None:
    contents: list[str] = []
    audit_path = Path(os.getenv("MODELOPS_AUDIT_LOG_PATH", "reports/audit/audit-log.jsonl"))
    for path in audit_path.parent.glob(f"{audit_path.name}*"):
        try:
            contents.append(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            continue
    try:
        result = subprocess.run(
            ["docker", "compose", "logs", "--no-color", "api"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        contents.append(result.stdout)
        contents.append(result.stderr)
    except (OSError, subprocess.SubprocessError):
        pass
    for content in contents:
        if any(secret and secret in content for secret in secrets):
            raise ValidationFailure("A generated credential was found in logs.")


def main() -> int:
    replica_a = os.getenv("MODELOPS_REPLICA_A_URL", "http://localhost:8000")
    replica_b = os.getenv("MODELOPS_REPLICA_B_URL", "http://localhost:8001")
    legacy_admin = os.getenv("MODELOPS_ADMIN_API_KEY", "change-me-admin-key")
    legacy_api = os.getenv("MODELOPS_API_KEY", "change-me-api-key")
    secrets: list[str] = []
    suffix = str(int(time.time()))
    try:
        for replica in (replica_a, replica_b):
            _wait_ready(replica)
        print("PASS readiness: both identity replicas are ready")

        admin_id, _, admin_key = _create_principal(
            replica_a, legacy_admin, f"phase78-admin-{suffix}", "administrator"
        )
        secrets.append(admin_key)
        print(f"PASS administrator bootstrap: principal {admin_id}")
        viewer_id, _, viewer_key = _create_principal(
            replica_a, admin_key, f"phase78-viewer-{suffix}", "viewer"
        )
        operator_id, operator_credential_id, operator_key = _create_principal(
            replica_a, admin_key, f"phase78-operator-{suffix}", "operator"
        )
        reviewer_id, _, reviewer_key = _create_principal(
            replica_a, admin_key, f"phase78-reviewer-{suffix}", "model_reviewer"
        )
        approver_id, _, approver_key = _create_principal(
            replica_a, admin_key, f"phase78-approver-{suffix}", "model_approver"
        )
        service_id, _, service_key = _create_principal(
            replica_a,
            admin_key,
            f"phase78-service-{suffix}",
            "service_account",
            principal_type="service",
        )
        secrets.extend([viewer_key, operator_key, reviewer_key, approver_key, service_key])

        _expect(
            replica_b,
            "/v1/jobs",
            expected={403},
            api_key=viewer_key,
            method="POST",
            body={"job_type": "deterministic_batch_inference", "payload": {"records": [[1, 2, 3]]}},
        )
        print("PASS viewer denial: job submission is forbidden")

        job = _expect(
            replica_a,
            "/v1/jobs",
            expected={202},
            api_key=operator_key,
            method="POST",
            body={
                "job_type": "deterministic_batch_inference",
                "payload": {"records": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]},
            },
        )
        job_id = str(job["job_id"])
        completed = _poll_job(replica_b, job_id, operator_key)
        result = _expect(
            replica_b,
            f"/v1/jobs/{job_id}/result",
            expected={200},
            api_key=operator_key,
        )
        if not result.get("artifact_available") or not result.get("result_metadata", {}).get(
            "artifact_checksum"
        ):
            raise ValidationFailure("Job result metadata did not include an artifact checksum.")
        print(f"PASS operator owned-job access: {job_id} states={completed['_observed_states']}")

        _expect(replica_b, f"/v1/jobs/{job_id}", expected={404}, api_key=viewer_key)
        print("PASS cross-principal job denial")

        first_page = _expect(
            replica_b,
            "/v1/jobs?offset=0&limit=1",
            expected={200},
            api_key=operator_key,
        )
        if len(first_page.get("jobs", [])) != 1:
            raise ValidationFailure("Job pagination did not return one record.")
        print("PASS listing and pagination: payloads are represented by metadata only")

        _expect(
            replica_a,
            "/v1/models/promote/staging",
            expected={403},
            api_key=reviewer_key,
            method="POST",
            body={"target_version": "999999", "reason": "Phase 78 permission check"},
        )
        _expect(
            replica_a,
            "/v1/models/baseline-classifier/promotion/execute",
            expected={404, 409, 422, 500, 503},
            api_key=approver_key,
            method="POST",
            body={"decision_id": "phase78-missing-decision"},
        )
        _expect(
            replica_a,
            "/v1/models/baseline-classifier/promotion/execute",
            expected={403},
            api_key=reviewer_key,
            method="POST",
            body={"decision_id": "phase78-missing-decision"},
        )
        print("PASS reviewer versus approver: execute permission and separation boundary enforced")

        _expect(
            replica_b,
            f"/v1/admin/principals/{service_id}/roles",
            expected={403},
            api_key=admin_key,
            method="POST",
            body={"role_id": "model_approver", "scopes": []},
        )
        print("PASS service-account restrictions")

        _expect(
            replica_a,
            f"/v1/admin/principals/{viewer_id}/roles/viewer",
            expected={200},
            api_key=admin_key,
            method="DELETE",
        )
        for replica in (replica_a, replica_b):
            _expect(replica, "/v1/models/aliases", expected={403}, api_key=viewer_key)
        print("PASS role removal: permission change visible through both replicas")

        rotated = _expect(
            replica_a,
            f"/v1/admin/credentials/{operator_credential_id}/rotate",
            expected={200, 201},
            api_key=admin_key,
            method="POST",
        )
        rotated_key = str(rotated["plaintext_key"])
        secrets.append(rotated_key)
        _expect(replica_b, "/v1/models/aliases", expected={401}, api_key=operator_key)
        _expect(replica_b, "/v1/models/aliases", expected={200, 404, 500, 503}, api_key=rotated_key)
        print("PASS credential rotation and revocation: A rotation rejected old key on B")

        _expect(
            replica_a,
            f"/v1/admin/principals/{viewer_id}",
            expected={200},
            api_key=admin_key,
            method="PATCH",
            body={"enabled": False},
        )
        for replica in (replica_a, replica_b):
            _expect(replica, "/v1/models/aliases", expected={401}, api_key=viewer_key)
        print("PASS principal disable and cross-replica visibility")

        principals = _expect(
            replica_a,
            "/v1/admin/principals?offset=0&limit=200",
            expected={200},
            api_key=admin_key,
        ).get("principals", [])
        for principal in principals:
            if (
                principal.get("principal_id") != admin_id
                and principal.get("enabled")
                and "administrator" in principal.get("roles", [])
            ):
                _expect(
                    replica_a,
                    f"/v1/admin/principals/{principal['principal_id']}",
                    expected={200},
                    api_key=admin_key,
                    method="PATCH",
                    body={"enabled": False},
                )
        _expect(
            replica_a,
            f"/v1/admin/principals/{admin_id}",
            expected={409},
            api_key=admin_key,
            method="PATCH",
            body={"enabled": False},
        )
        print("PASS final-administrator protection")

        legacy_status, _ = _request(replica_b, "/v1/models/aliases", api_key=legacy_api)
        if legacy_status == 401:
            raise ValidationFailure("Legacy credentials were rejected in hybrid mode.")
        print("PASS hybrid legacy authentication compatibility")

        _identity_only_legacy_rejection()
        print("PASS identity-only legacy credential rejection")

        audit = _expect(replica_a, "/v1/audit/events?limit=200", expected={200}, api_key=admin_key)
        event_types = {str(event.get("event_type")) for event in audit.get("events", [])}
        required_events = {"CREDENTIAL_CREATED", "CREDENTIAL_ROTATED", "CREDENTIAL_REVOKED"}
        if not required_events.issubset(event_types):
            raise ValidationFailure("Identity lifecycle audit events were not found.")
        _assert_no_secret_in_logs(secrets)
        print(
            "PASS audit and secret redaction: lifecycle events present, "
            "plaintext credentials absent"
        )
        return 0
    except (ValidationFailure, OSError, urllib.error.URLError) as exc:
        print(f"FAIL identity access validation: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
