"""Central configurable prototype assumptions for Engine Oil analytics."""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Tuple

OIL_PREDICTION_VERSION = "engine-oil-prediction-v1"
OIL_DATA_GENERATOR_VERSION = "engine-oil-synthetic-data-v1"

OIL_TEMP_MIN_C = -30.0
OIL_TEMP_MAX_C = 160.0
VISCOSITY_MIN_CST = 0.0
VISCOSITY_MAX_CST = 30.0
PRESSURE_MIN_BAR = 0.0
PRESSURE_MAX_BAR = 8.0
CONTAMINATION_MIN_PCT = 0.0
CONTAMINATION_MAX_PCT = 100.0


@dataclass(frozen=True)
class OilConfig:
    min_usable_readings: int = 10
    min_engine_hours_span: float = 5.0
    trend_max_readings: int = 50

    viscosity_nominal_cst: float = 11.5
    viscosity_low_alert_cst: float = 8.0
    viscosity_high_alert_cst: float = 14.0
    viscosity_service_limit_cst: float = 8.0

    contamination_warning_pct: float = 4.0
    contamination_service_limit_pct: float = 8.0

    temperature_high_alert_c: float = 120.0
    pressure_low_alert_bar: float = 1.5
    pressure_high_alert_bar: float = 6.0

    min_contamination_rate_pct_per_hour: float = 1e-6
    min_viscosity_loss_cst_per_hour: float = 1e-6
    max_rul_hours: float = 10_000.0

    bootstrap_samples: int = 300
    bootstrap_seed: int = 42
    bootstrap_block_length: int = 5
    bootstrap_min_valid_samples: int = 20
    interval_level: float = 0.95

    prediction_version: str = OIL_PREDICTION_VERSION
    data_generator_version: str = OIL_DATA_GENERATOR_VERSION

    def __post_init__(self) -> None:
        numeric = (
            "min_engine_hours_span",
            "viscosity_nominal_cst",
            "viscosity_low_alert_cst",
            "viscosity_high_alert_cst",
            "viscosity_service_limit_cst",
            "contamination_warning_pct",
            "contamination_service_limit_pct",
            "temperature_high_alert_c",
            "pressure_low_alert_bar",
            "pressure_high_alert_bar",
            "min_contamination_rate_pct_per_hour",
            "min_viscosity_loss_cst_per_hour",
            "max_rul_hours",
            "interval_level",
        )
        for name in numeric:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{name} must be a finite number")
        for name in (
            "min_usable_readings",
            "trend_max_readings",
            "bootstrap_samples",
            "bootstrap_seed",
            "bootstrap_block_length",
            "bootstrap_min_valid_samples",
        ):
            value = getattr(self, name)
            if int(value) != value:
                raise ValueError(f"{name} must be an integer")
        if self.min_usable_readings < 2 or self.trend_max_readings < self.min_usable_readings:
            raise ValueError("reading thresholds must allow at least two trend points")
        if self.min_engine_hours_span < 0:
            raise ValueError("min_engine_hours_span must be non-negative")
        if not (VISCOSITY_MIN_CST < self.viscosity_service_limit_cst <= self.viscosity_low_alert_cst < self.viscosity_nominal_cst):
            raise ValueError("viscosity service/low/nominal ordering is invalid")
        if self.viscosity_high_alert_cst <= self.viscosity_nominal_cst:
            raise ValueError("viscosity_high_alert_cst must exceed nominal")
        if not (0 <= self.contamination_warning_pct < self.contamination_service_limit_pct <= CONTAMINATION_MAX_PCT):
            raise ValueError("contamination warning/service thresholds are invalid")
        if not (OIL_TEMP_MIN_C < self.temperature_high_alert_c <= OIL_TEMP_MAX_C):
            raise ValueError("temperature_high_alert_c out of range")
        if not (PRESSURE_MIN_BAR < self.pressure_low_alert_bar < self.pressure_high_alert_bar <= PRESSURE_MAX_BAR):
            raise ValueError("pressure alert bounds are invalid")
        if self.max_rul_hours <= 0:
            raise ValueError("max_rul_hours must be positive")
        if not (0.0 < self.interval_level < 1.0):
            raise ValueError("interval_level must be within (0, 1)")
        if self.bootstrap_samples < 1 or self.bootstrap_min_valid_samples < 1 or self.bootstrap_block_length < 1:
            raise ValueError("bootstrap settings must be positive")

    def with_overrides(self, **overrides: object) -> "OilConfig":
        return replace(self, **overrides)


def default_oil_config() -> OilConfig:
    return OilConfig()


__all__ = [
    "CONTAMINATION_MAX_PCT",
    "CONTAMINATION_MIN_PCT",
    "OIL_DATA_GENERATOR_VERSION",
    "OIL_PREDICTION_VERSION",
    "OIL_TEMP_MAX_C",
    "OIL_TEMP_MIN_C",
    "PRESSURE_MAX_BAR",
    "PRESSURE_MIN_BAR",
    "VISCOSITY_MAX_CST",
    "VISCOSITY_MIN_CST",
    "OilConfig",
    "default_oil_config",
]
