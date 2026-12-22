"""Tire telemetry extraction and validation.

This module is independent of backend/FastAPI/DB imports and never reads
legacy Brake Pad carrier columns (`temperature`, `thickness`,
`braking_frequency`). It works with mappings or ORM-like objects and returns
structured data-quality flags.

Timestamp policy:
- Extracted timestamps are normalized to timezone-aware UTC.
- Existing naive database timestamps are interpreted as UTC and documented
  with the `naive_timestamp_assumed_utc` flag.
- Stage 1 does not calculate RUL in days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any, Iterable, Mapping, Optional, Tuple

from .tire_config import ALIGNMENT_STATES, TireConfig, default_tire_config


@dataclass(frozen=True)
class TireReading:
    """Validated dedicated Tire telemetry reading."""

    timestamp: datetime
    mileage_km: float
    tread_depth_mm: float
    tire_pressure_psi: float
    tire_temperature_c: float
    alignment_status: str
    vehicle_id: Any = None
    component_id: Any = None
    reading_id: Any = None
    source_index: int = 0
    timestamp_was_naive: bool = False
    duplicate_mileage: bool = False
    duplicate_timestamp: bool = False


@dataclass(frozen=True)
class TireExtractionResult:
    """Structured result of extracting Tire telemetry."""

    status: str
    readings: Tuple[TireReading, ...] = ()
    flags: Tuple[str, ...] = ()
    reasons: Tuple[str, ...] = ()
    issue_counts: Tuple[Tuple[str, int], ...] = ()
    input_count: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    duplicate_mileage_count: int = 0
    duplicate_timestamp_count: int = 0
    non_monotonic_mileage_count: int = 0
    mileage_span_km: float = 0.0
    timestamp_span_seconds: float = 0.0

    @property
    def usable(self) -> bool:
        return self.status == "ok"

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "readings": list(self.readings),
            "flags": list(self.flags),
            "reasons": list(self.reasons),
            "issue_counts": dict(self.issue_counts),
            "input_count": self.input_count,
            "accepted_count": self.accepted_count,
            "rejected_count": self.rejected_count,
            "duplicate_mileage_count": self.duplicate_mileage_count,
            "duplicate_timestamp_count": self.duplicate_timestamp_count,
            "non_monotonic_mileage_count": self.non_monotonic_mileage_count,
            "mileage_span_km": self.mileage_span_km,
            "timestamp_span_seconds": self.timestamp_span_seconds,
        }


def _get(record: Any, name: str, default: Any = None) -> Any:
    if isinstance(record, Mapping):
        return record.get(name, default)
    return getattr(record, name, default)


def _has(record: Any, name: str) -> bool:
    if isinstance(record, Mapping):
        return name in record
    return hasattr(record, name)


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _parse_timestamp(value: Any) -> tuple[Optional[datetime], Optional[str]]:
    """Return (UTC-aware datetime, error_code). Naive values assumed UTC."""
    if value is None:
        return None, "missing:timestamp"
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None, "missing:timestamp"
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None, "invalid:timestamp"
    else:
        return None, "invalid:timestamp"

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc), None
    return dt.astimezone(timezone.utc), None


def _validate_alignment(value: Any) -> tuple[Optional[str], Optional[str]]:
    if value is None:
        return None, "missing:alignment_status"
    if not isinstance(value, str):
        return None, "invalid:alignment_status"
    text = value.strip().upper()
    if text not in ALIGNMENT_STATES:
        return None, "invalid:alignment_status"
    return text, None


def extract_tire_readings(
    records: Iterable[Any],
    *,
    component_type: str = "Tire",
    vehicle_id: Any = None,
    component_id: Any = None,
    config: Optional[TireConfig] = None,
) -> TireExtractionResult:
    """Validate and chronologically order dedicated Tire readings.

    `component_type` is the expected component type for the dataset. If a
    record carries its own `component_type`, non-Tire records are rejected and
    counted. Optional `vehicle_id`/`component_id` filters reject mismatches
    when those identifiers are present on input records.

    Invalid individual records are rejected with issue codes. Valid records are
    retained in chronological order with duplicate/non-monotonic flags. The
    result is `insufficient_data` when usable reading count or mileage span is
    below configuration; no placeholder values are fabricated.
    """
    cfg = config or default_tire_config()
    issue_counts: dict[str, int] = {}

    def add_issue(code: str) -> None:
        issue_counts[code] = issue_counts.get(code, 0) + 1

    normalized_component_type = (
        component_type.strip() if isinstance(component_type, str) else ""
    )
    record_list = list(records)
    if normalized_component_type != "Tire":
        add_issue("invalid_component_type")
        return TireExtractionResult(
            status="invalid_component",
            flags=("invalid_component_type",),
            reasons=("dataset_component_type_not_tire",),
            issue_counts=(("invalid_component_type", 1),),
            input_count=len(record_list),
        )

    accepted: list[TireReading] = []
    rejected_count = 0
    naive_count = 0

    for index, record in enumerate(record_list):
        record_errors: list[str] = []

        record_component_type = _get(record, "component_type", None)
        if record_component_type is not None:
            if not isinstance(record_component_type, str) or record_component_type.strip() != "Tire":
                record_errors.append("non_tire_component")

        record_vehicle_id = _get(record, "vehicle_id", None)
        if vehicle_id is not None and record_vehicle_id is not None and record_vehicle_id != vehicle_id:
            record_errors.append("vehicle_mismatch")

        record_component_id = _get(record, "component_id", None)
        if component_id is not None and record_component_id is not None and record_component_id != component_id:
            record_errors.append("component_mismatch")

        # Never read/fallback to Brake carrier columns.
        tread = _get(record, "tread_depth_mm", None)
        pressure = _get(record, "tire_pressure_psi", None)
        temperature = _get(record, "tire_temperature_c", None)
        mileage = _get(record, "mileage", None)
        if mileage is None and _has(record, "mileage_km"):
            mileage = _get(record, "mileage_km", None)
        alignment = _get(record, "alignment_status", None)
        timestamp_value = _get(record, "timestamp", None)

        def validate_numeric(
            field_name: str,
            value: Any,
            low: float,
            high: float,
        ) -> Optional[float]:
            if value is None:
                record_errors.append(f"missing:{field_name}")
                return None
            if not _is_finite_number(value):
                record_errors.append(f"invalid:{field_name}")
                return None
            numeric = float(value)
            if not (low <= numeric <= high):
                record_errors.append(f"out_of_range:{field_name}")
                return None
            return numeric

        tread_ok = validate_numeric(
            "tread_depth_mm", tread, cfg.tread_min_mm, cfg.tread_max_mm
        )
        pressure_ok = validate_numeric(
            "tire_pressure_psi", pressure, cfg.pressure_min_psi, cfg.pressure_max_psi
        )
        temperature_ok = validate_numeric(
            "tire_temperature_c",
            temperature,
            cfg.temperature_min_c,
            cfg.temperature_max_c,
        )
        mileage_ok = validate_numeric(
            "mileage", mileage, 0.0, float("inf")
        )

        alignment_ok, alignment_error = _validate_alignment(alignment)
        if alignment_error:
            record_errors.append(alignment_error)

        timestamp_ok, timestamp_error = _parse_timestamp(timestamp_value)
        if timestamp_error:
            record_errors.append(timestamp_error)
        timestamp_was_naive = bool(
            timestamp_ok is not None
            and isinstance(timestamp_value, datetime)
            and timestamp_value.tzinfo is None
        )
        if timestamp_ok is not None and isinstance(timestamp_value, str):
            # ISO string with no offset is also interpreted as UTC.
            try:
                raw = timestamp_value.strip()
                if raw and datetime.fromisoformat(raw.replace("Z", "+00:00")).tzinfo is None:
                    timestamp_was_naive = True
            except ValueError:
                pass

        if record_errors:
            rejected_count += 1
            for code in record_errors:
                add_issue(code)
            continue

        if timestamp_was_naive:
            naive_count += 1

        accepted.append(
            TireReading(
                timestamp=timestamp_ok,  # type: ignore[arg-type]
                mileage_km=mileage_ok,  # type: ignore[arg-type]
                tread_depth_mm=tread_ok,  # type: ignore[arg-type]
                tire_pressure_psi=pressure_ok,  # type: ignore[arg-type]
                tire_temperature_c=temperature_ok,  # type: ignore[arg-type]
                alignment_status=alignment_ok,  # type: ignore[arg-type]
                vehicle_id=record_vehicle_id,
                component_id=record_component_id,
                reading_id=_get(record, "id", None),
                source_index=index,
                timestamp_was_naive=timestamp_was_naive,
            )
        )

    if naive_count:
        add_issue("naive_timestamp_assumed_utc")

    # Chronological order with stable source-order tie-break.
    accepted.sort(key=lambda r: (r.timestamp, r.source_index))

    # Duplicate and monotonic mileage diagnostics. Duplicates are retained and
    # flagged; Stage 2 defines the analysis-window policy.
    seen_mileage: list[float] = []
    seen_timestamps: set[datetime] = set()
    duplicate_mileage_count = 0
    duplicate_timestamp_count = 0
    non_monotonic_count = 0
    flagged: list[TireReading] = []
    previous_mileage: Optional[float] = None
    tolerance = 1e-9

    for reading in accepted:
        is_dup_mileage = any(
            abs(reading.mileage_km - existing) <= tolerance
            for existing in seen_mileage
        )
        is_dup_timestamp = reading.timestamp in seen_timestamps
        if is_dup_mileage:
            duplicate_mileage_count += 1
            add_issue("duplicate_mileage")
        if is_dup_timestamp:
            duplicate_timestamp_count += 1
            add_issue("duplicate_timestamp")

        if previous_mileage is not None:
            delta = reading.mileage_km - previous_mileage
            if delta < -tolerance:
                non_monotonic_count += 1
                add_issue("non_monotonic_mileage")

        seen_mileage.append(reading.mileage_km)
        seen_timestamps.add(reading.timestamp)
        if previous_mileage is None or abs(reading.mileage_km - previous_mileage) > tolerance:
            previous_mileage = reading.mileage_km

        flagged.append(
            TireReading(
                timestamp=reading.timestamp,
                mileage_km=reading.mileage_km,
                tread_depth_mm=reading.tread_depth_mm,
                tire_pressure_psi=reading.tire_pressure_psi,
                tire_temperature_c=reading.tire_temperature_c,
                alignment_status=reading.alignment_status,
                vehicle_id=reading.vehicle_id,
                component_id=reading.component_id,
                reading_id=reading.reading_id,
                source_index=reading.source_index,
                timestamp_was_naive=reading.timestamp_was_naive,
                duplicate_mileage=is_dup_mileage,
                duplicate_timestamp=is_dup_timestamp,
            )
        )

    if rejected_count:
        add_issue("rejected_records")

    mileage_span = 0.0
    timestamp_span_seconds = 0.0
    if flagged:
        mileages = [r.mileage_km for r in flagged]
        mileage_span = max(mileages) - min(mileages)
        timestamp_span_seconds = (
            flagged[-1].timestamp - flagged[0].timestamp
        ).total_seconds()

    reasons: list[str] = []
    if len(flagged) < int(cfg.min_usable_readings):
        reasons.append("insufficient_readings")
        add_issue("insufficient_readings")
    if mileage_span < cfg.min_mileage_span_km:
        reasons.append("insufficient_mileage_span")
        add_issue("insufficient_mileage_span")

    status = "ok" if not reasons else "insufficient_data"
    flags = tuple(sorted(issue_counts.keys()))
    return TireExtractionResult(
        status=status,
        readings=tuple(flagged),
        flags=flags,
        reasons=tuple(reasons),
        issue_counts=tuple(sorted(issue_counts.items())),
        input_count=len(record_list),
        accepted_count=len(flagged),
        rejected_count=rejected_count,
        duplicate_mileage_count=duplicate_mileage_count,
        duplicate_timestamp_count=duplicate_timestamp_count,
        non_monotonic_mileage_count=non_monotonic_count,
        mileage_span_km=mileage_span,
        timestamp_span_seconds=timestamp_span_seconds,
    )


__all__ = [
    "TireExtractionResult",
    "TireReading",
    "extract_tire_readings",
]
