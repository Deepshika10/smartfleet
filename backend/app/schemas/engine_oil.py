"""Engine Oil telemetry validation.

Pure validation helpers plus an optional Pydantic model for future API use.
No database imports. Never coerces missing values to zero.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel, field_validator

OIL_TEMP_MIN_C = -30.0
OIL_TEMP_MAX_C = 160.0
VISCOSITY_MIN_CST = 0.0
VISCOSITY_MAX_CST = 30.0
PRESSURE_MIN_BAR = 0.0
PRESSURE_MAX_BAR = 8.0
CONTAMINATION_MIN_PCT = 0.0
CONTAMINATION_MAX_PCT = 100.0

# Fields belonging to other components; rejected on Engine Oil payloads.
FOREIGN_FIELDS = (
    "temperature",
    "thickness",
    "braking_frequency",
    "tread_depth_mm",
    "tire_pressure_psi",
    "tire_temperature_c",
    "alignment_status",
)
ENGINE_OIL_ONLY_FIELDS = (
    "oil_temperature_c",
    "oil_viscosity_cst",
    "oil_pressure_bar",
    "oil_contamination_pct",
    "engine_hours",
)


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def validate_engine_oil_reading(data: dict) -> tuple[dict | None, list[str]]:
    """Validate an Engine Oil telemetry dict.

    Returns (cleaned_dict, errors). Missing required fields, NaN/inf,
    out-of-range or negative values, and foreign Brake Pad / Tire fields
    are all reported as errors.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return None, ["invalid:engine_oil_reading_not_a_dict"]

    for field in FOREIGN_FIELDS:
        if field in data and data[field] is not None:
            errors.append(f"unexpected_field_for_engine_oil:{field}")

    cleaned: dict = {}

    temp = data.get("oil_temperature_c")
    if temp is None:
        errors.append("missing:oil_temperature_c")
    elif not _is_finite_number(temp):
        errors.append("invalid:oil_temperature_c")
    elif not (OIL_TEMP_MIN_C <= float(temp) <= OIL_TEMP_MAX_C):
        errors.append("out_of_range:oil_temperature_c")
    else:
        cleaned["oil_temperature_c"] = float(temp)

    viscosity = data.get("oil_viscosity_cst")
    if viscosity is None:
        errors.append("missing:oil_viscosity_cst")
    elif not _is_finite_number(viscosity):
        errors.append("invalid:oil_viscosity_cst")
    elif not (VISCOSITY_MIN_CST <= float(viscosity) <= VISCOSITY_MAX_CST):
        errors.append("out_of_range:oil_viscosity_cst")
    else:
        cleaned["oil_viscosity_cst"] = float(viscosity)

    pressure = data.get("oil_pressure_bar")
    if pressure is None:
        errors.append("missing:oil_pressure_bar")
    elif not _is_finite_number(pressure):
        errors.append("invalid:oil_pressure_bar")
    elif not (PRESSURE_MIN_BAR <= float(pressure) <= PRESSURE_MAX_BAR):
        errors.append("out_of_range:oil_pressure_bar")
    else:
        cleaned["oil_pressure_bar"] = float(pressure)

    contamination = data.get("oil_contamination_pct")
    if contamination is None:
        errors.append("missing:oil_contamination_pct")
    elif not _is_finite_number(contamination):
        errors.append("invalid:oil_contamination_pct")
    elif not (CONTAMINATION_MIN_PCT <= float(contamination) <= CONTAMINATION_MAX_PCT):
        errors.append("out_of_range:oil_contamination_pct")
    else:
        cleaned["oil_contamination_pct"] = float(contamination)

    hours = data.get("engine_hours")
    if hours is None:
        errors.append("missing:engine_hours")
    elif not _is_finite_number(hours):
        errors.append("invalid:engine_hours")
    elif float(hours) < 0:
        errors.append("negative:engine_hours")
    else:
        cleaned["engine_hours"] = float(hours)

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


def validate_no_engine_oil_fields(data: dict, context: str = "brake") -> list[str]:
    """Report Engine Oil-specific fields present on a non-oil payload."""
    if not isinstance(data, dict):
        return []
    return [
        f"unexpected_field_for_{context}:{field}"
        for field in ENGINE_OIL_ONLY_FIELDS
        if field in data and data[field] is not None
    ]


def validate_engine_hours_monotonic(new_hours: Any, latest_hours: Any) -> list[str]:
    """Engine hours must not decrease versus the latest persisted reading."""
    if latest_hours is None:
        return []
    if not _is_finite_number(new_hours) or not _is_finite_number(latest_hours):
        return ["invalid:engine_hours_for_monotonicity_check"]
    if float(new_hours) < float(latest_hours) - 1e-9:
        return ["decreasing_engine_hours"]
    return []


class EngineOilReadingCreate(BaseModel):
    """Pydantic model for future Engine Oil ingestion endpoints."""

    vehicle_id: int
    component_id: int
    oil_temperature_c: float
    oil_viscosity_cst: float
    oil_pressure_bar: float
    oil_contamination_pct: float
    engine_hours: float
    mileage: float

    @field_validator(
        "oil_temperature_c",
        "oil_viscosity_cst",
        "oil_pressure_bar",
        "oil_contamination_pct",
        "engine_hours",
        "mileage",
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("must be a finite number")
        return value

    @field_validator("oil_temperature_c")
    @classmethod
    def _temp_range(cls, value: float) -> float:
        if not OIL_TEMP_MIN_C <= float(value) <= OIL_TEMP_MAX_C:
            raise ValueError(
                f"oil_temperature_c must be within [{OIL_TEMP_MIN_C}, {OIL_TEMP_MAX_C}]"
            )
        return value

    @field_validator("oil_viscosity_cst")
    @classmethod
    def _viscosity_range(cls, value: float) -> float:
        if not VISCOSITY_MIN_CST <= float(value) <= VISCOSITY_MAX_CST:
            raise ValueError(
                f"oil_viscosity_cst must be within [{VISCOSITY_MIN_CST}, {VISCOSITY_MAX_CST}]"
            )
        return value

    @field_validator("oil_pressure_bar")
    @classmethod
    def _pressure_range(cls, value: float) -> float:
        if not PRESSURE_MIN_BAR <= float(value) <= PRESSURE_MAX_BAR:
            raise ValueError(
                f"oil_pressure_bar must be within [{PRESSURE_MIN_BAR}, {PRESSURE_MAX_BAR}]"
            )
        return value

    @field_validator("oil_contamination_pct")
    @classmethod
    def _contamination_range(cls, value: float) -> float:
        if not CONTAMINATION_MIN_PCT <= float(value) <= CONTAMINATION_MAX_PCT:
            raise ValueError(
                f"oil_contamination_pct must be within "
                f"[{CONTAMINATION_MIN_PCT}, {CONTAMINATION_MAX_PCT}]"
            )
        return value

    @field_validator("engine_hours", "mileage")
    @classmethod
    def _non_negative(cls, value: float) -> float:
        if float(value) < 0:
            raise ValueError("engine_hours and mileage must be non-negative")
        return value


__all__ = [
    "CONTAMINATION_MAX_PCT",
    "CONTAMINATION_MIN_PCT",
    "ENGINE_OIL_ONLY_FIELDS",
    "OIL_TEMP_MAX_C",
    "OIL_TEMP_MIN_C",
    "PRESSURE_MAX_BAR",
    "PRESSURE_MIN_BAR",
    "VISCOSITY_MAX_CST",
    "VISCOSITY_MIN_CST",
    "EngineOilReadingCreate",
    "validate_engine_hours_monotonic",
    "validate_engine_oil_reading",
    "validate_no_engine_oil_fields",
]
