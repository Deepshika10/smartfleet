"""Battery telemetry extraction and validation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Optional, Tuple

from ml.battery.battery_config import (
    BATTERY_TEMP_MAX_C,
    BATTERY_TEMP_MIN_C,
    SOC_MAX_PCT,
    SOC_MIN_PCT,
    BatteryConfig,
    default_battery_config,
)
from ml.common.telemetry import (
    get_record_value,
    is_finite_number,
    parse_utc_timestamp,
)


@dataclass(frozen=True)
class BatteryReading:
    timestamp: datetime
    charge_cycles: float
    mileage_km: float
    state_of_charge_pct: float
    battery_temperature_c: float
    internal_resistance_mohm: float
    voltage_v: float
    vehicle_id: Any = None
    component_id: Any = None
    reading_id: Any = None
    source_index: int = 0
    duplicate_charge_cycles: bool = False
    duplicate_timestamp: bool = False


@dataclass(frozen=True)
class BatteryExtractionResult:
    status: str
    readings: Tuple[BatteryReading, ...] = ()
    flags: Tuple[str, ...] = ()
    reasons: Tuple[str, ...] = ()
    input_count: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    duplicate_charge_cycles_count: int = 0
    duplicate_timestamp_count: int = 0
    non_monotonic_charge_cycles_count: int = 0
    charge_cycle_span: float = 0.0

    @property
    def usable(self) -> bool:
        return self.status == "ok"


def extract_battery_readings(
    records: Iterable[Any],
    *,
    component_type: str = "Battery",
    vehicle_id: Any = None,
    component_id: Any = None,
    config: Optional[BatteryConfig] = None,
) -> BatteryExtractionResult:
    cfg = config or default_battery_config()
    record_list = list(records)
    issues: dict[str, int] = {}

    def issue(code: str) -> None:
        issues[code] = issues.get(code, 0) + 1

    if not isinstance(component_type, str) or component_type.strip() != "Battery":
        return BatteryExtractionResult(
            status="invalid_component",
            flags=("invalid_component_type",),
            reasons=("dataset_component_type_not_battery",),
            input_count=len(record_list),
        )

    accepted: list[BatteryReading] = []
    rejected = 0
    for index, record in enumerate(record_list):
        errors: list[str] = []
        rec_type = get_record_value(record, "component_type", None)
        if rec_type is not None and (not isinstance(rec_type, str) or rec_type.strip() != "Battery"):
            errors.append("non_battery_component")
        rec_vehicle = get_record_value(record, "vehicle_id", None)
        rec_component = get_record_value(record, "component_id", None)
        if vehicle_id is not None and rec_vehicle is not None and rec_vehicle != vehicle_id:
            errors.append("vehicle_mismatch")
        if component_id is not None and rec_component is not None and rec_component != component_id:
            errors.append("component_mismatch")

        def number(field: str, low: float, high: float, strictly_positive: bool = False) -> Optional[float]:
            value = get_record_value(record, field, None)
            if value is None:
                errors.append(f"missing:{field}")
                return None
            if not is_finite_number(value):
                errors.append(f"invalid:{field}")
                return None
            numeric = float(value)
            if strictly_positive:
                if numeric <= 0:
                    errors.append(f"non_positive:{field}")
                    return None
            elif not (low <= numeric <= high):
                errors.append(f"out_of_range:{field}")
                return None
            return numeric

        soc = number("state_of_charge_pct", SOC_MIN_PCT, SOC_MAX_PCT)
        temp = number("battery_temperature_c", BATTERY_TEMP_MIN_C, BATTERY_TEMP_MAX_C)
        cycles = number("charge_cycles", 0.0, float("inf"))
        resistance = number("internal_resistance_mohm", 0.0, float("inf"), strictly_positive=True)
        voltage = number("voltage_v", 0.0, float("inf"))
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
            BatteryReading(
                timestamp=timestamp,  # type: ignore[arg-type]
                charge_cycles=cycles,  # type: ignore[arg-type]
                mileage_km=mileage,  # type: ignore[arg-type]
                state_of_charge_pct=soc,  # type: ignore[arg-type]
                battery_temperature_c=temp,  # type: ignore[arg-type]
                internal_resistance_mohm=resistance,  # type: ignore[arg-type]
                voltage_v=voltage,  # type: ignore[arg-type]
                vehicle_id=rec_vehicle,
                component_id=rec_component,
                reading_id=get_record_value(record, "id", None),
                source_index=index,
            )
        )

    accepted.sort(key=lambda r: (r.timestamp, r.source_index))
    seen_cycles: list[float] = []
    seen_timestamps: set[datetime] = set()
    flagged: list[BatteryReading] = []
    dup_cycles = dup_ts = nonmono = 0
    prev_cycles: Optional[float] = None
    for reading in accepted:
        is_dup_c = any(abs(reading.charge_cycles - c) <= 1e-9 for c in seen_cycles)
        is_dup_t = reading.timestamp in seen_timestamps
        if is_dup_c:
            dup_cycles += 1
            issue("duplicate_charge_cycles")
        if is_dup_t:
            dup_ts += 1
            issue("duplicate_timestamp")
        if prev_cycles is not None and reading.charge_cycles < prev_cycles - 1e-9:
            nonmono += 1
            issue("non_monotonic_charge_cycles")
        seen_cycles.append(reading.charge_cycles)
        seen_timestamps.add(reading.timestamp)
        if prev_cycles is None or abs(reading.charge_cycles - prev_cycles) > 1e-9:
            prev_cycles = reading.charge_cycles
        flagged.append(
            BatteryReading(
                **{
                    **reading.__dict__,
                    "duplicate_charge_cycles": is_dup_c,
                    "duplicate_timestamp": is_dup_t,
                }
            )
        )

    reasons: list[str] = []
    if len(flagged) < cfg.min_usable_readings:
        reasons.append("insufficient_readings")
        issue("insufficient_readings")
    span = (max(r.charge_cycles for r in flagged) - min(r.charge_cycles for r in flagged)) if flagged else 0.0
    if span < cfg.min_charge_cycle_span:
        reasons.append("insufficient_charge_cycle_span")
        issue("insufficient_charge_cycle_span")
    if rejected:
        issue("rejected_records")

    return BatteryExtractionResult(
        status="ok" if not reasons else "insufficient_data",
        readings=tuple(flagged),
        flags=tuple(sorted(issues)),
        reasons=tuple(reasons),
        input_count=len(record_list),
        accepted_count=len(flagged),
        rejected_count=rejected,
        duplicate_charge_cycles_count=dup_cycles,
        duplicate_timestamp_count=dup_ts,
        non_monotonic_charge_cycles_count=nonmono,
        charge_cycle_span=span,
    )
