import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

correlation_id_ctx: ContextVar[str | None] = ContextVar("correlation_id", default=None)
workflow_id_ctx: ContextVar[str | None] = ContextVar("workflow_id", default=None)


class StructuredFormatter(logging.Formatter):
    """Formats log records as single-line JSON with correlation identifiers."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        corr_id = correlation_id_ctx.get()
        wf_id = workflow_id_ctx.get()
        if corr_id:
            payload["correlation_id"] = corr_id
        if wf_id:
            payload["workflow_id"] = wf_id

        for key in (
            "research_id",
            "workflow_id",
            "task_id",
            "agent_id",
            "execution_id",
            "event_type",
            "duration_ms",
            "retry_count",
        ):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(debug: bool = False) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    root = logging.getLogger("genesis")
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    root.handlers.clear()
    root.addHandler(handler)
    root.propagate = False


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"genesis.{name}")
