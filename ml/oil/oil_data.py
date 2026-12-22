"""Engine Oil telemetry extraction and validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, Optional, Tuple

from ml.common.telemetry import (
    get_record_value,
    is_finite_number,
    parse_utc_timestamp,
)
from ml.oil.oil_config import (
    CONTAMINATION_MAX_PCT,
    CONTAMINATION_MIN_PCT,
    OIL_TEMP_MAX_C,
    OIL_TEMP_MIN_C,
    PRESSURE_MAX_BAR,
    PRESSURE_MIN_BAR,
    VISCOSITY_MAX_CST,
    VISCOSITY_MIN_CST,
    OilConfig,
    default_oil_config,
)


@dataclass(frozen=True)
class OilReading:
    timestamp: datetime
    engine_hours: float
    mileage_km: float
    oil_temperature_c: float
    oil_viscosity_cst: float
    oil_pressure_bar: float
    oil_contamination_pct: float
    vehicle_id: Any = None
    component_id: Any = None
    reading_id: Any = None
    source_index: int = 0
    duplicate_engine_hours: bool = False
    duplicate_timestamp: bool = False


@dataclass(frozen=True)
class OilExtractionResult:
    status: str
    readings: Tuple[OilReading, ...] = ()
    flags: Tuple[str, ...] = ()
    reasons: Tuple[str, ...] = ()
    input_count: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    duplicate_engine_hours_count: int = 0
    duplicate_timestamp_count: int = 0
    non_monotonic_engine_hours_count: int = 0
    engine_hours_span: float = 0.0

    @property
    def usable(self) -> bool:
        return self.status == "ok"


def extract_oil_readings(
    records: Iterable[Any],
    *,
    component_type: str = "Engine Oil",
    vehicle_id: Any = None,
    component_id: Any = None,
    config: Optional[OilConfig] = None,
) -> OilExtractionResult:
    cfg = config or default_oil_config()
    record_list = list(records)
    issues: dict[str, int] = {}

    def issue(code: str) -> None:
        issues[code] = issues.get(code, 0) + 1

    if not isinstance(component_type, str) or component_type.strip() != "Engine Oil":
        return OilExtractionResult(
            status="invalid_component",
            flags=("invalid_component_type",),
            reasons=("dataset_component_type_not_engine_oil",),
            input_count=len(record_list),
        )

    accepted: list[OilReading] = []
    rejected = 0
    for index, record in enumerate(record_list):
        errors: list[str] = []
        rec_type = get_record_value(record, "component_type", None)
        if rec_type is not None and (not isinstance(rec_type, str) or rec_type.strip() != "Engine Oil"):
            errors.append("non_engine_oil_component")
        rec_vehicle = get_record_value(record, "vehicle_id", None)
        rec_component = get_record_value(record, "component_id", None)
        if vehicle_id is not None and rec_vehicle is not None and rec_vehicle != vehicle_id:
            errors.append("vehicle_mismatch")
        if component_id is not None and rec_component is not None and rec_component != component_id:
            errors.append("component_mismatch")

        def number(field: str, low: float, high: float) -> Optional[float]:
            value = get_record_value(record, field, None)
            if value is None:
                errors.append(f"missing:{field}")
                return None
            if not is_finite_number(value):
                errors.append(f"invalid:{field}")
                return None
            numeric = float(value)
            if not (low <= numeric <= high):
                errors.append(f"out_of_range:{field}")
                return None
            return numeric

        temp = number("oil_temperature_c", OIL_TEMP_MIN_C, OIL_TEMP_MAX_C)
        viscosity = number("oil_viscosity_cst", VISCOSITY_MIN_CST, VISCOSITY_MAX_CST)
        pressure = number("oil_pressure_bar", PRESSURE_MIN_BAR, PRESSURE_MAX_BAR)
        contamination = number("oil_contamination_pct", CONTAMINATION_MIN_PCT, CONTAMINATION_MAX_PCT)
        hours = number("engine_hours", 0.0, float("inf"))
        mileage_value = get_record_value(record, "mileage", None)
        if mileage_value is None:
            mileage_value = get_record_value(record, "mileage_km", None)

        def number_value(field: str, value: Any, low: float, high: float) -> Optional[float]:
            if value is None:
                errors.append(f"missing:{field}")
                return None
            if not is_finite_number(value):
                errors.append(f"invalid:{field}")
                return None
            numeric = float(value)
            if not (low <= numeric <= high):
                errors.append(f"out_of_range:{field}")
                return None
            return numeric

        mileage = number_value("mileage", mileage_value, 0.0, float("inf"))
        timestamp, ts_error, _ = parse_utc_timestamp(get_record_value(record, "timestamp", None))
        if ts_error:
            errors.append(ts_error)

        if errors:
            rejected += 1
            for code in errors:
                issue(code)
            continue
        accepted.append(
            OilReading(
                timestamp=timestamp,  # type: ignore[arg-type]
                engine_hours=hours,  # type: ignore[arg-type]
                mileage_km=mileage,  # type: ignore[arg-type]
                oil_temperature_c=temp,  # type: ignore[arg-type]
                oil_viscosity_cst=viscosity,  # type: ignore[arg-type]
                oil_pressure_bar=pressure,  # type: ignore[arg-type]
                oil_contamination_pct=contamination,  # type: ignore[arg-type]
                vehicle_id=rec_vehicle,
                component_id=rec_component,
                reading_id=get_record_value(record, "id", None),
                source_index=index,
            )
        )

    accepted.sort(key=lambda r: (r.timestamp, r.source_index))
    seen_hours: list[float] = []
    seen_timestamps: set[datetime] = set()
    flagged: list[OilReading] = []
    dup_hours = dup_ts = nonmono = 0
    prev_hours: Optional[float] = None
    for reading in accepted:
        is_dup_h = any(abs(reading.engine_hours - h) <= 1e-9 for h in seen_hours)
        is_dup_t = reading.timestamp in seen_timestamps
        if is_dup_h:
            dup_hours += 1
            issue("duplicate_engine_hours")
        if is_dup_t:
            dup_ts += 1
            issue("duplicate_timestamp")
        if prev_hours is not None and reading.engine_hours < prev_hours - 1e-9:
            nonmono += 1
            issue("non_monotonic_engine_hours")
        seen_hours.append(reading.engine_hours)
        seen_timestamps.add(reading.timestamp)
        if prev_hours is None or abs(reading.engine_hours - prev_hours) > 1e-9:
            prev_hours = reading.engine_hours
        flagged.append(
            OilReading(
                **{
                    **reading.__dict__,
                    "duplicate_engine_hours": is_dup_h,
                    "duplicate_timestamp": is_dup_t,
                }
            )
        )

    reasons: list[str] = []
    if len(flagged) < cfg.min_usable_readings:
        reasons.append("insufficient_readings")
        issue("insufficient_readings")
    span = (max(r.engine_hours for r in flagged) - min(r.engine_hours for r in flagged)) if flagged else 0.0
    if span < cfg.min_engine_hours_span:
        reasons.append("insufficient_engine_hours_span")
        issue("insufficient_engine_hours_span")
    if rejected:
        issue("rejected_records")

    return OilExtractionResult(
        status="ok" if not reasons else "insufficient_data",
        readings=tuple(flagged),
        flags=tuple(sorted(issues)),
        reasons=tuple(reasons),
        input_count=len(record_list),
        accepted_count=len(flagged),
        rejected_count=rejected,
        duplicate_engine_hours_count=dup_hours,
        duplicate_timestamp_count=dup_ts,
        non_monotonic_engine_hours_count=nonmono,
        engine_hours_span=span,
    )
