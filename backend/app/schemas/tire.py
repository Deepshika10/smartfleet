"""Tire telemetry validation.

Pure validation helpers plus an optional Pydantic model for future API use.
No database imports. Never coerces missing values to zero.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel, field_validator

TREAD_MIN_MM = 0.0
TREAD_MAX_MM = 12.0
PRESSURE_MIN_PSI = 20.0
PRESSURE_MAX_PSI = 50.0
TEMP_MIN_C = -20.0
TEMP_MAX_C = 120.0

ALIGNMENT_STATES = ("OK", "SUSPECT", "MISALIGNED")
DEFAULT_ALIGNMENT = "OK"

BRAKE_ONLY_FIELDS = ("temperature", "thickness", "braking_frequency")
TIRE_ONLY_FIELDS = (
    "tread_depth_mm",
    "tire_pressure_psi",
    "tire_temperature_c",
    "alignment_status",
)


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def validate_alignment(value: Any) -> tuple[str | None, str | None]:
    """Return (normalized_value, error). None value means missing."""
    if value is None:
        return None, "missing:alignment_status"
    if not isinstance(value, str):
        return None, "invalid:alignment_status"
    text = value.strip().upper()
    if text not in ALIGNMENT_STATES:
        return None, "invalid:alignment_status"
    return text, None


def validate_tire_reading(data: dict) -> tuple[dict | None, list[str]]:
    """Validate a tire telemetry dict.

    Returns (cleaned_dict, errors). Missing required fields, NaN/inf,
    out-of-range values, invalid alignment, and Brake Pad-specific fields
    are all reported as errors.
    """
    errors: list[str] = []
    if not isinstance(data, dict):
        return None, ["invalid:tire_reading_not_a_dict"]

    for field in BRAKE_ONLY_FIELDS:
        if field in data and data[field] is not None:
            errors.append(f"unexpected_field_for_tire:{field}")

    cleaned: dict = {}

    tread = data.get("tread_depth_mm")
    if tread is None:
        errors.append("missing:tread_depth_mm")
    elif not _is_finite_number(tread):
        errors.append("invalid:tread_depth_mm")
    elif not (TREAD_MIN_MM <= float(tread) <= TREAD_MAX_MM):
        errors.append("out_of_range:tread_depth_mm")
    else:
        cleaned["tread_depth_mm"] = float(tread)

    pressure = data.get("tire_pressure_psi")
    if pressure is None:
        errors.append("missing:tire_pressure_psi")
    elif not _is_finite_number(pressure):
        errors.append("invalid:tire_pressure_psi")
    elif not (PRESSURE_MIN_PSI <= float(pressure) <= PRESSURE_MAX_PSI):
        errors.append("out_of_range:tire_pressure_psi")
    else:
        cleaned["tire_pressure_psi"] = float(pressure)

    temp = data.get("tire_temperature_c")
    if temp is None:
        errors.append("missing:tire_temperature_c")
    elif not _is_finite_number(temp):
        errors.append("invalid:tire_temperature_c")
    elif not (TEMP_MIN_C <= float(temp) <= TEMP_MAX_C):
        errors.append("out_of_range:tire_temperature_c")
    else:
        cleaned["tire_temperature_c"] = float(temp)

    mileage = data.get("mileage")
    if mileage is None:
        errors.append("missing:mileage")
    elif not _is_finite_number(mileage):
        errors.append("invalid:mileage")
    elif float(mileage) < 0:
        errors.append("negative:mileage")
    else:
        cleaned["mileage"] = float(mileage)

    if "alignment_status" not in data or data.get("alignment_status") is None:
        cleaned["alignment_status"] = DEFAULT_ALIGNMENT
    else:
        aligned, err = validate_alignment(data.get("alignment_status"))
        if err:
            errors.append(err)
        else:
            cleaned["alignment_status"] = aligned

    if errors:
        return None, errors
    return cleaned, []


def validate_no_tire_fields(data: dict, context: str = "brake") -> list[str]:
    """Report Tire-specific fields present on a non-tire payload."""
    if not isinstance(data, dict):
        return []
    return [
        f"unexpected_field_for_{context}:{field}"
        for field in TIRE_ONLY_FIELDS
        if field in data and data[field] is not None
    ]


def validate_mileage_monotonic(new_mileage: Any, latest_mileage: Any) -> list[str]:
    """Mileage must not decrease versus the latest persisted reading."""
    if latest_mileage is None:
        return []
    if not _is_finite_number(new_mileage) or not _is_finite_number(latest_mileage):
        return ["invalid:mileage_for_monotonicity_check"]
    if float(new_mileage) < float(latest_mileage) - 1e-9:
        return ["decreasing_mileage"]
    return []


class TireReadingCreate(BaseModel):
    """Pydantic model for future tire ingestion endpoints."""

    vehicle_id: int
    component_id: int
    tread_depth_mm: float
    tire_pressure_psi: float
    tire_temperature_c: float
    mileage: float
    alignment_status: Literal["OK", "SUSPECT", "MISALIGNED"] = DEFAULT_ALIGNMENT  # type: ignore[valid-type]

    @field_validator(
        "tread_depth_mm", "tire_pressure_psi", "tire_temperature_c", "mileage"
    )
    @classmethod
    def _finite(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("must be a finite number")
        return value

    @field_validator("tread_depth_mm")
    @classmethod
    def _tread_range(cls, value: float) -> float:
        if not TREAD_MIN_MM <= float(value) <= TREAD_MAX_MM:
            raise ValueError(f"tread_depth_mm must be within [{TREAD_MIN_MM}, {TREAD_MAX_MM}]")
        return value

    @field_validator("tire_pressure_psi")
    @classmethod
    def _pressure_range(cls, value: float) -> float:
        if not PRESSURE_MIN_PSI <= float(value) <= PRESSURE_MAX_PSI:
            raise ValueError(f"tire_pressure_psi must be within [{PRESSURE_MIN_PSI}, {PRESSURE_MAX_PSI}]")
        return value

    @field_validator("tire_temperature_c")
    @classmethod
    def _temp_range(cls, value: float) -> float:
        if not TEMP_MIN_C <= float(value) <= TEMP_MAX_C:
            raise ValueError(f"tire_temperature_c must be within [{TEMP_MIN_C}, {TEMP_MAX_C}]")
        return value

    @field_validator("mileage")
    @classmethod
    def _mileage_non_negative(cls, value: float) -> float:
        if float(value) < 0:
            raise ValueError("mileage must be non-negative")
        return value

    @field_validator("alignment_status", mode="before")
    @classmethod
    def _normalize_alignment(cls, value: Any) -> Any:
        if value is None:
            return DEFAULT_ALIGNMENT
        if isinstance(value, str):
            text = value.strip().upper()
            if text in ALIGNMENT_STATES:
                return text
        raise ValueError("alignment_status must be one of OK, SUSPECT, MISALIGNED")


__all__ = [
    "ALIGNMENT_STATES",
    "DEFAULT_ALIGNMENT",
    "TREAD_MIN_MM",
    "TREAD_MAX_MM",
    "PRESSURE_MIN_PSI",
    "PRESSURE_MAX_PSI",
    "TEMP_MIN_C",
    "TEMP_MAX_C",
    "TireReadingCreate",
    "validate_alignment",
    "validate_mileage_monotonic",
    "validate_no_tire_fields",
    "validate_tire_reading",
]
