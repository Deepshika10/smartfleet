"""Central configuration for Tire predictive analytics.

Important:
- These are prototype assumptions, not universal engineering specifications.
- Real deployments should use the vehicle manufacturer's recommended placard
  tire pressure. The default 32 PSI reference is a synthetic assumption.
- All units are explicit in field names and documentation.
- Keep thresholds here rather than hardcoding them throughout ML modules.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Tuple

ALIGNMENT_STATES: Tuple[str, ...] = ("OK", "SUSPECT", "MISALIGNED")

# Version identifiers for provenance in generated datasets and future models.
TIRE_PREDICTION_VERSION = "tire-prediction-v2"
TIRE_DATA_GENERATOR_VERSION = "tire-synthetic-data-v1"
TIRE_DATASET_SCHEMA_VERSION = "tire-dataset-schema-v1"

# Physical telemetry bounds mirror backend/app/schemas/tire.py without importing
# backend code into the ML package. Tests guard consistency with backend bounds.
TREAD_MIN_MM = 0.0
TREAD_MAX_MM = 12.0
PRESSURE_MIN_PSI = 20.0
PRESSURE_MAX_PSI = 50.0
TEMPERATURE_MIN_C = -20.0
TEMPERATURE_MAX_C = 120.0


@dataclass(frozen=True)
class TireConfig:
    """Configurable prototype assumptions for Tire analytics."""

    min_safe_tread_mm: float = 1.6
    warning_tread_mm: float = 3.0

    # Synthetic assumption; future deployments should use vehicle placard data.
    reference_pressure_psi: float = 32.0
    pressure_low_alert_psi: float = 28.0
    pressure_high_alert_psi: float = 36.0

    # Reference band describes normal operating temperature; alert threshold
    # flags sustained elevated temperature.
    reference_temperature_min_c: float = 15.0
    reference_temperature_max_c: float = 35.0
    temperature_alert_c: float = 80.0

    min_usable_readings: int = 10
    min_mileage_span_km: float = 50.0
    max_rul_km: float = 100_000.0

    # Stage 2 trend/bootstrap settings.
    trend_max_readings: int = 50
    min_wear_rate_mm_per_1000km: float = 1e-6
    bootstrap_samples: int = 300
    bootstrap_seed: int = 42
    bootstrap_block_length: int = 5
    bootstrap_min_valid_samples: int = 20
    interval_level: float = 0.95

    # Physical validation bounds for dedicated Tire telemetry fields.
    tread_min_mm: float = TREAD_MIN_MM
    tread_max_mm: float = TREAD_MAX_MM
    pressure_min_psi: float = PRESSURE_MIN_PSI
    pressure_max_psi: float = PRESSURE_MAX_PSI
    temperature_min_c: float = TEMPERATURE_MIN_C
    temperature_max_c: float = TEMPERATURE_MAX_C

    prediction_version: str = TIRE_PREDICTION_VERSION
    data_generator_version: str = TIRE_DATA_GENERATOR_VERSION
    dataset_schema_version: str = TIRE_DATASET_SCHEMA_VERSION

    def __post_init__(self) -> None:
        def require_finite(name: str, value: float) -> None:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a finite number")
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite")

        numeric_fields = (
            "min_safe_tread_mm",
            "warning_tread_mm",
            "reference_pressure_psi",
            "pressure_low_alert_psi",
            "pressure_high_alert_psi",
            "reference_temperature_min_c",
            "reference_temperature_max_c",
            "temperature_alert_c",
            "min_usable_readings",
            "min_mileage_span_km",
            "max_rul_km",
            "min_wear_rate_mm_per_1000km",
            "bootstrap_block_length",
            "interval_level",
            "tread_min_mm",
            "tread_max_mm",
            "pressure_min_psi",
            "pressure_max_psi",
            "temperature_min_c",
            "temperature_max_c",
        )
        for field_name in numeric_fields:
            require_finite(field_name, getattr(self, field_name))

        if self.tread_min_mm < 0 or self.tread_max_mm <= self.tread_min_mm:
            raise ValueError("tread bounds must be ordered and non-negative")
        if not (self.tread_min_mm <= self.min_safe_tread_mm <= self.tread_max_mm):
            raise ValueError("min_safe_tread_mm must be within tread bounds")
        if not (self.min_safe_tread_mm < self.warning_tread_mm <= self.tread_max_mm):
            raise ValueError("warning_tread_mm must exceed min_safe_tread_mm and be within tread bounds")
        if self.pressure_max_psi <= self.pressure_min_psi:
            raise ValueError("pressure bounds must be ordered")
        if not (self.pressure_min_psi <= self.pressure_low_alert_psi < self.reference_pressure_psi):
            raise ValueError("pressure_low_alert_psi must be below reference pressure and within bounds")
        if not (self.reference_pressure_psi < self.pressure_high_alert_psi <= self.pressure_max_psi):
            raise ValueError("pressure_high_alert_psi must be above reference pressure and within bounds")
        if self.temperature_max_c <= self.temperature_min_c:
            raise ValueError("temperature bounds must be ordered")
        if not (self.temperature_min_c <= self.reference_temperature_min_c < self.reference_temperature_max_c):
            raise ValueError("reference temperature band must be ordered and within bounds")
        if not (self.reference_temperature_max_c <= self.temperature_alert_c <= self.temperature_max_c):
            raise ValueError("temperature_alert_c must be at or above reference max and within bounds")
        if int(self.min_usable_readings) != self.min_usable_readings or self.min_usable_readings < 1:
            raise ValueError("min_usable_readings must be a positive integer")
        if self.min_mileage_span_km < 0:
            raise ValueError("min_mileage_span_km must be non-negative")
        if self.max_rul_km <= 0:
            raise ValueError("max_rul_km must be positive")
        for int_name in (
            "trend_max_readings",
            "bootstrap_samples",
            "bootstrap_seed",
            "bootstrap_block_length",
            "bootstrap_min_valid_samples",
        ):
            value = getattr(self, int_name)
            if int(value) != value:
                raise ValueError(f"{int_name} must be an integer")
        if self.trend_max_readings < self.min_usable_readings:
            raise ValueError("trend_max_readings must be >= min_usable_readings")
        if self.min_wear_rate_mm_per_1000km < 0:
            raise ValueError("min_wear_rate_mm_per_1000km must be non-negative")
        if self.bootstrap_samples < 1 or self.bootstrap_min_valid_samples < 1:
            raise ValueError("bootstrap sample counts must be positive")
        if self.bootstrap_block_length < 1:
            raise ValueError("bootstrap_block_length must be positive")
        if not (0.0 < self.interval_level < 1.0):
            raise ValueError("interval_level must be within (0, 1)")
        for version_name in (
            "prediction_version",
            "data_generator_version",
            "dataset_schema_version",
        ):
            value = getattr(self, version_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{version_name} must be a non-empty string")

    def with_overrides(self, **overrides: object) -> "TireConfig":
        """Return a validated copy with selected fields replaced."""
        return replace(self, **overrides)


def default_tire_config() -> TireConfig:
    """Return the default Stage 1 Tire configuration."""
    return TireConfig()


__all__ = [
    "ALIGNMENT_STATES",
    "PRESSURE_MAX_PSI",
    "PRESSURE_MIN_PSI",
    "TEMPERATURE_MAX_C",
    "TEMPERATURE_MIN_C",
    "TIRE_DATASET_SCHEMA_VERSION",
    "TIRE_DATA_GENERATOR_VERSION",
    "TIRE_PREDICTION_VERSION",
    "TREAD_MAX_MM",
    "TREAD_MIN_MM",
    "TireConfig",
    "default_tire_config",
]
