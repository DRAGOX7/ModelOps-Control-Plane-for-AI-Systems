"""Safe local and MinIO-backed job artifacts."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from modelops.persistence.errors import PersistenceError

_SAFE_JOB_ID = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


def _validate_job_id(job_id: str) -> str:
    if not _SAFE_JOB_ID.fullmatch(job_id):
        raise ValueError("Invalid job identifier for artifact storage.")
    return job_id


class LocalJobArtifactStore:
    """Filesystem implementation used by the SQLite single-node backend."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _job_root(self, job_id: str) -> Path:
        path = (self.root / _validate_job_id(job_id)).resolve()
        if self.root not in path.parents:
            raise ValueError("Artifact path escaped the configured root.")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def put_payload(self, job_id: str, payload: Mapping[str, Any]) -> None:
        path = self._job_root(job_id) / "payload.json"
        path.write_text(json.dumps(dict(payload), sort_keys=True), encoding="utf-8")

    def load_payload(self, job_id: str) -> dict[str, Any]:
        path = self._job_root(job_id) / "payload.json"
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise PersistenceError("Stored job payload is not a JSON object.")
        return loaded

    def put_file(self, job_id: str, path: Path) -> str:
        source = path.resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        target = self._job_root(job_id) / "result.json"
        target.write_bytes(source.read_bytes())
        return hashlib.sha256(target.read_bytes()).hexdigest()

    def read_json(self, job_id: str) -> dict[str, Any] | None:
        path = self._job_root(job_id) / "result.json"
        if not path.is_file():
            return None
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else None

    def delete(self, job_id: str) -> None:
        job_root = self._job_root(job_id)
        for path in job_root.glob("*.json"):
            path.unlink(missing_ok=True)
        job_root.rmdir()

    def healthcheck(self) -> bool:
        return self.root.is_dir()


class MinioJobArtifactStore:
    """S3-compatible implementation for PostgreSQL/multi-replica mode."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str,
        max_download_bytes: int = 1_048_576,
    ) -> None:
        self.bucket = bucket
        self.max_download_bytes = max_download_bytes
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover - minimal installs only
            raise PersistenceError("boto3 is required for MinIO artifact storage.") from exc
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )

    @staticmethod
    def _key(job_id: str, name: str) -> str:
        _validate_job_id(job_id)
        if name not in {"payload.json", "result.json"}:
            raise ValueError("Unsupported artifact name.")
        return f"modelops-jobs/{job_id}/{name}"

    def put_payload(self, job_id: str, payload: Mapping[str, Any]) -> None:
        body = json.dumps(dict(payload), sort_keys=True).encode("utf-8")
        self.client.put_object(
            Bucket=self.bucket,
            Key=self._key(job_id, "payload.json"),
            Body=body,
            ContentType="application/json",
        )

    def load_payload(self, job_id: str) -> dict[str, Any]:
        response = self.client.get_object(Bucket=self.bucket, Key=self._key(job_id, "payload.json"))
        body = response["Body"].read(self.max_download_bytes + 1)
        if len(body) > self.max_download_bytes:
            raise PersistenceError("Stored job payload exceeds the configured download limit.")
        loaded = json.loads(body)
        if not isinstance(loaded, dict):
            raise PersistenceError("Stored job payload is not a JSON object.")
        return loaded

    def put_file(self, job_id: str, path: Path) -> str:
        body = path.read_bytes()
        if len(body) > self.max_download_bytes:
            raise PersistenceError("Job artifact exceeds the configured upload limit.")
        checksum = hashlib.sha256(body).hexdigest()
        self.client.put_object(
            Bucket=self.bucket,
            Key=self._key(job_id, "result.json"),
            Body=body,
            ContentType="application/json",
        )
        return checksum

    def read_json(self, job_id: str) -> dict[str, Any] | None:
        response = self.client.get_object(Bucket=self.bucket, Key=self._key(job_id, "result.json"))
        body = response["Body"].read(self.max_download_bytes + 1)
        if len(body) > self.max_download_bytes:
            raise PersistenceError("Job artifact exceeds the configured download limit.")
        loaded = json.loads(body)
        return loaded if isinstance(loaded, dict) else None

    def delete(self, job_id: str) -> None:
        for name in ("payload.json", "result.json"):
            self.client.delete_object(Bucket=self.bucket, Key=self._key(job_id, name))

    def healthcheck(self) -> bool:
        self.client.head_bucket(Bucket=self.bucket)
        return True
