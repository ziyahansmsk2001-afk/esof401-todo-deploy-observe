import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON for Loki/Promtail."""

    def format(self, record: logging.LogRecord) -> str:
        log_payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "esof401-todo-api",
            "student_name": os.getenv("STUDENT_NAME", "Ad Soyad"),
            "student_id": os.getenv("STUDENT_ID", "2026000000"),
            "message": record.getMessage(),
        }
        # Attach optional structured context fields if provided via `extra`
        for field in ("method", "path", "status_code", "duration_ms", "task_id"):
            value = getattr(record, field, None)
            if value is not None:
                log_payload[field] = value

        if record.exc_info:
            log_payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_payload, ensure_ascii=False)


def get_logger(name: str = "esof401_todo") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
