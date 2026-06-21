from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

PREDICTION_LOG_PATH = Path("reports/inference/predictions.jsonl")


def generate_request_id() -> str:
    return str(uuid4())


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_prediction_log(
    record: dict[str, Any],
    output_path: Path = PREDICTION_LOG_PATH,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    enriched_record = {
        "timestamp_utc": utc_now_iso(),
        **record,
    }

    with output_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(enriched_record, sort_keys=True) + "\n")

    return output_path


def read_prediction_logs(
    input_path: Path = PREDICTION_LOG_PATH,
) -> list[dict[str, Any]]:
    if not input_path.exists():
        return []

    records: list[dict[str, Any]] = []

    with input_path.open("r", encoding="utf-8") as file:
        for line in file:
            stripped_line = line.strip()

            if not stripped_line:
                continue

            records.append(json.loads(stripped_line))

    return records
