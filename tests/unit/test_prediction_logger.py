import json
from pathlib import Path

from modelops.monitoring.prediction_logger import read_prediction_logs, write_prediction_log


def test_write_prediction_log_appends_jsonl_records(tmp_path: Path) -> None:
    log_path = tmp_path / "predictions.jsonl"

    write_prediction_log(
        {
            "request_id": "request-1",
            "prediction": 1,
            "latency_ms": 10.5,
        },
        output_path=log_path,
    )
    write_prediction_log(
        {
            "request_id": "request-2",
            "prediction": 0,
            "latency_ms": 20.5,
        },
        output_path=log_path,
    )

    lines = log_path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 2

    first_record = json.loads(lines[0])
    second_record = json.loads(lines[1])

    assert first_record["request_id"] == "request-1"
    assert second_record["request_id"] == "request-2"
    assert "timestamp_utc" in first_record


def test_read_prediction_logs_returns_empty_list_when_file_missing(tmp_path: Path) -> None:
    log_path = tmp_path / "missing.jsonl"

    records = read_prediction_logs(log_path)

    assert records == []
