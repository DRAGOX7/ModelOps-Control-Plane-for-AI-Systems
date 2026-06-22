import json
import logging

from modelops.serving.logging import build_log_record, log_event


def test_build_log_record_includes_event_and_fields() -> None:
    record = build_log_record(
        "prediction_completed",
        request_id="request-1",
        latency_ms=12.5,
    )

    assert record == {
        "event": "prediction_completed",
        "request_id": "request-1",
        "latency_ms": 12.5,
    }


def test_log_event_writes_json_log(caplog) -> None:  # type: ignore[no-untyped-def]
    with caplog.at_level(logging.INFO, logger="modelops.serving"):
        log_event(
            "batch_prediction_completed",
            batch_id="batch-1",
            row_count=2,
        )

    assert len(caplog.records) == 1

    payload = json.loads(caplog.records[0].message)

    assert payload == {
        "batch_id": "batch-1",
        "event": "batch_prediction_completed",
        "row_count": 2,
    }
