"""Battery telemetry validation.

Pure validation helpers plus an optional Pydantic model for future API use.
No database imports. Never coerces missing values to zero.

charge_cycles are cumulative Equivalent Full Cycles (EFC):
1.0 EFC = one full 100%-SoC discharge equivalent, accumulated from
discharged capacity only. Charging never directly increments EFC.
"""

import math
from typing import Any

from pydantic import BaseModel, field_validator

SOC_MIN_PCT = 0.0
SOC_MAX_PCT = 100.0
BATTERY_TEMP_MIN_C = -20.0
BATTERY_TEMP_MAX_C = 100.0

# Fields belonging to other components; rejected on Battery payloads.
# Canonical counts: Brake Pad 3, Tire 4, Engine Oil 5. Mileage is shared
# and is never treated as foreign.
FOREIGN_FIELDS = (
    "temperature",
    "thickness",
    "braking_frequency",
    "tread_depth_mm",
    "tire_pressure_psi",
    "tire_temperature_c",
    "alignment_status",
    "oil_temperature_c",
    "oil_viscosity_cst",
    "oil_pressure_bar",
    "oil_contamination_pct",
    "engine_hours",
)
BATTERY_ONLY_FIELDS = (
    "state_of_charge_pct",
    "battery_temperature_c",
    "charge_cycles",
    "internal_resistance_mohm",
    "voltage_v",
)


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def validate_battery_reading(data: dict) -> tuple[dict | None, list[str]]:
    """Validate a Battery telemetry dict.

    Returns (cleaned_dict, errors). Missing required fields, NaN/inf,
    out-of-range or non-positive values, and foreign Brake Pad / Tire /
    Engine Oil fields are all reported as errors.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return None, ["invalid:battery_reading_not_a_dict"]

    for field in FOREIGN_FIELDS:
        if field in data and data[field] is not None:
            errors.append(f"unexpected_field_for_battery:{field}")

    cleaned: dict = {}

    soc = data.get("state_of_charge_pct")
    if soc is None:
        errors.append("missing:state_of_charge_pct")
    elif not _is_finite_number(soc):
        errors.append("invalid:state_of_charge_pct")
    elif not (SOC_MIN_PCT <= float(soc) <= SOC_MAX_PCT):
        errors.append("out_of_range:state_of_charge_pct")
    else:
        cleaned["state_of_charge_pct"] = float(soc)

    temp = data.get("battery_temperature_c")
    if temp is None:
        errors.append("missing:battery_temperature_c")
    elif not _is_finite_number(temp):
        errors.append("invalid:battery_temperature_c")
    elif not (BATTERY_TEMP_MIN_C <= float(temp) <= BATTERY_TEMP_MAX_C):
        errors.append("out_of_range:battery_temperature_c")
    else:
        cleaned["battery_temperature_c"] = float(temp)

    cycles = data.get("charge_cycles")
    if cycles is None:
        errors.append("missing:charge_cycles")
    elif not _is_finite_number(cycles):
        errors.append("invalid:charge_cycles")
    elif float(cycles) < 0:
        errors.append("negative:charge_cycles")
    else:
        cleaned["charge_cycles"] = float(cycles)

    resistance = data.get("internal_resistance_mohm")
    if resistance is None:
        errors.append("missing:internal_resistance_mohm")
    elif not _is_finite_number(resistance):
        errors.append("invalid:internal_resistance_mohm")
    elif float(resistance) <= 0:
        errors.append("non_positive:internal_resistance_mohm")
    else:
        cleaned["internal_resistance_mohm"] = float(resistance)

    voltage = data.get("voltage_v")
    if voltage is None:
        errors.append("missing:voltage_v")
    elif not _is_finite_number(voltage):
        errors.append("invalid:voltage_v")
    elif float(voltage) < 0:
        errors.append("negative:voltage_v")
    else:
        cleaned["voltage_v"] = float(voltage)

    mileage = data.get("mileage")
    if mileage is None:
        errors.append("missing:mileage")
    elif not _is_finite_number(mileage):
        errors.append("invalid:mileage")
    elif float(mileage) < 0:
        errors.append("negative:mileage")
    else:
        cleaned["mileage"] = float(mileage)

    if errors:
        return None, errors
    return cleaned, []


def validate_no_battery_fields(data: dict, context: str = "brake") -> list[str]:
    """Report Battery-specific fields present on a non-battery payload."""
    if not isinstance(data, dict):
        return []
    return [
        f"unexpected_field_for_{context}:{field}"
        for field in BATTERY_ONLY_FIELDS
        if field in data and data[field] is not None
    ]


def validate_charge_cycles_monotonic(new_cycles: Any, latest_cycles: Any) -> list[str]:
    """EFC must not decrease versus the latest persisted reading."""
    if latest_cycles is None:
        return []
    if not _is_finite_number(new_cycles) or not _is_finite_number(latest_cycles):
        return ["invalid:charge_cycles_for_monotonicity_check"]
    if float(new_cycles) < float(latest_cycles) - 1e-9:
        return ["decreasing_charge_cycles"]
    return []


class BatteryReadingCreate(BaseModel):
    """Pydantic model for future Battery ingestion endpoints."""

    vehicle_id: int
    component_id: int
    state_of_charge_pct: float
    battery_temperature_c: float
    charge_cycles: float
    internal_resistance_mohm: float
    voltage_v: float
    mileage: float

    @field_validator(
        "state_of_charge_pct",
        "battery_temperature_c",
        "charge_cycles",
        "internal_resistance_mohm",
        "voltage_v",
        "mileage",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("must be a finite number")
        return value

    @field_validator("state_of_charge_pct")
    @classmethod
    def _soc_range(cls, value: float) -> float:
        if not SOC_MIN_PCT <= float(value) <= SOC_MAX_PCT:
            raise ValueError(
                f"state_of_charge_pct must be within [{SOC_MIN_PCT}, {SOC_MAX_PCT}]"
            )
        return value

    @field_validator("battery_temperature_c")
    @classmethod
    def _temp_range(cls, value: float) -> float:
        if not BATTERY_TEMP_MIN_C <= float(value) <= BATTERY_TEMP_MAX_C:
            raise ValueError(
                "battery_temperature_c must be within "
                f"[{BATTERY_TEMP_MIN_C}, {BATTERY_TEMP_MAX_C}]"
            )
        return value

    @field_validator("charge_cycles")
    @classmethod
    def _cycles_non_negative(cls, value: float) -> float:
        if float(value) < 0:
            raise ValueError("charge_cycles must be non-negative")
        return value

    @field_validator("internal_resistance_mohm")
    @classmethod
    def _resistance_positive(cls, value: float) -> float:
        if float(value) <= 0:
            raise ValueError("internal_resistance_mohm must be strictly positive")
        return value

    @field_validator("voltage_v", "mileage")
    @classmethod
    def _non_negative(cls, value: float) -> float:
        if float(value) < 0:
            raise ValueError("voltage_v and mileage must be non-negative")
        return value


__all__ = [
    "BATTERY_ONLY_FIELDS",
    "BATTERY_TEMP_MAX_C",
    "BATTERY_TEMP_MIN_C",
    "SOC_MAX_PCT",
    "SOC_MIN_PCT",
    "BatteryReadingCreate",
    "validate_battery_reading",
    "validate_charge_cycles_monotonic",
    "validate_no_battery_fields",
]
