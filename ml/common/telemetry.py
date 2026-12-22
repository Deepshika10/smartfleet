"""Shared basic telemetry helpers for Oil and Battery extraction."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Mapping, Optional


def get_record_value(record: Any, name: str, default: Any = None) -> Any:
    if isinstance(record, Mapping):
        return record.get(name, default)
    return getattr(record, name, default)


def is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def parse_utc_timestamp(value: Any) -> tuple[Optional[datetime], Optional[str], bool]:
    """Return (UTC-aware datetime, error code, was_naive)."""
    if value is None:
        return None, "missing:timestamp", False
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None, "missing:timestamp", False
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None, "invalid:timestamp", False
    else:
        return None, "invalid:timestamp", False

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc), None, True
    return dt.astimezone(timezone.utc), None, False
