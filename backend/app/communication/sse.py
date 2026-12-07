import json
from typing import Any


def format_sse_data(payload: dict[str, Any], event_name: str | None = None) -> str:
    """Formats a payload as a Server-Sent Events frame."""
    lines: list[str] = []
    if event_name:
        lines.append(f"event: {event_name}")
    lines.append(f"data: {json.dumps(payload, default=str)}")
    return "\n".join(lines) + "\n\n"
