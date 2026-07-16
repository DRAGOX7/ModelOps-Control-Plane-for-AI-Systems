import json
import logging
from datetime import datetime, timezone


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        record.message = record.getMessage()
        return json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.message,
            },
            sort_keys=True,
        )


def configure_logging(level: str = "INFO", log_format: str = "json") -> None:
    formatter: logging.Formatter = (
        JsonLogFormatter()
        if log_format == "json"
        else logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    logging.basicConfig(
        level=level,
        handlers=[logging.StreamHandler()],
    )
    for handler in logging.getLogger().handlers:
        handler.setFormatter(formatter)
