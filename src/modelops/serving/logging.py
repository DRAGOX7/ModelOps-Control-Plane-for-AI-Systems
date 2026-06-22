from __future__ import annotations

import json
import logging
from typing import Any

LOGGER_NAME = "modelops.serving"


def get_serving_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


def build_log_record(
    event: str,
    **fields: Any,
) -> dict[str, object]:
    return {
        "event": event,
        **fields,
    }


def log_event(
    event: str,
    level: int = logging.INFO,
    **fields: Any,
) -> None:
    logger = get_serving_logger()
    record = build_log_record(event, **fields)

    logger.log(
        level,
        json.dumps(record, default=str, sort_keys=True),
    )
