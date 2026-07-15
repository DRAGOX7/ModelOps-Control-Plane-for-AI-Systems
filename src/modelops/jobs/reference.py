"""Deterministic reference job used to validate the job framework."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from modelops.jobs.contracts import JobCapabilities, JobExecutionContext, JobHandler
from modelops.jobs.executor import write_json_artifact
from modelops.jobs.models import JobResult


class DeterministicBatchInferenceHandler(JobHandler):
    job_type = "deterministic_batch_inference"
    max_records = 1000
    capabilities = JobCapabilities(
        idempotent=True,
        retry_on_worker_loss=True,
        max_attempts=3,
    )

    def validate_payload(self, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        records = payload.get("records")
        if not isinstance(records, list):
            raise ValueError("records must be a list.")
        if not records or len(records) > self.max_records:
            raise ValueError(f"records must contain between 1 and {self.max_records} rows.")
        normalized: list[dict[str, float] | list[float]] = []
        for index, record in enumerate(records):
            if isinstance(record, Mapping):
                if not record:
                    raise ValueError(f"record {index} must be a non-empty mapping.")
                try:
                    normalized.append({str(key): float(value) for key, value in record.items()})
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"record {index} must contain numeric values.") from exc
            elif isinstance(record, Sequence) and not isinstance(record, (str, bytes)):
                if not record:
                    raise ValueError(f"record {index} must be a non-empty numeric row.")
                try:
                    normalized.append([float(value) for value in record])
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"record {index} must contain numeric values.") from exc
            else:
                raise ValueError(f"record {index} must be a non-empty mapping or numeric row.")
        return {"records": normalized}

    def execute(self, payload: Mapping[str, Any], context: JobExecutionContext) -> JobResult:
        records = payload["records"]
        if not isinstance(records, list):
            raise ValueError("validated records payload is invalid.")

        predictions: list[dict[str, Any]] = []
        total = len(records)
        for index, record in enumerate(records):
            context.raise_if_cancelled()
            if not isinstance(record, (Mapping, Sequence)) or isinstance(record, (str, bytes)):
                raise ValueError("validated record is invalid.")
            values = (
                [float(value) for value in record.values()]
                if isinstance(record, Mapping)
                else [float(value) for value in record]
            )
            predictions.append(
                {
                    "row_index": index,
                    "score": sum(values) / len(values),
                    "prediction": int(sum(values) >= 0),
                }
            )
            context.update_progress((index + 1) / total)

        artifact_path = context.artifact_directory / "result.json"
        checksum = write_json_artifact(
            artifact_path,
            {"job_id": context.job_id, "predictions": predictions},
        )
        return JobResult(
            result_metadata={
                "result_count": len(predictions),
                "artifact_checksum": checksum,
            },
            artifact_path=str(artifact_path),
        )
