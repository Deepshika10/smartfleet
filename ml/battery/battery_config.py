"""Central configurable prototype assumptions for Battery analytics."""

from __future__ import annotations

from dataclasses import dataclass, replace
import math

BATTERY_PREDICTION_VERSION = "battery-prediction-v1"
BATTERY_DATA_GENERATOR_VERSION = "battery-synthetic-data-v1"

SOC_MIN_PCT = 0.0
SOC_MAX_PCT = 100.0
BATTERY_TEMP_MIN_C = -20.0
BATTERY_TEMP_MAX_C = 100.0


@dataclass(frozen=True)
class BatteryConfig:
    min_usable_readings: int = 10
    min_charge_cycle_span: float = 0.5  # EFC span; validated against generated data tests
    trend_max_readings: int = 50

    resistance_reference_mohm: float = 45.0
    resistance_high_alert_mohm: float = 65.0
    resistance_eol_mohm: float = 80.0

    temperature_high_alert_c: float = 45.0
    temperature_low_alert_c: float = 0.0
    voltage_low_alert_v: float = 315.0
    voltage_high_alert_v: float = 430.0

    min_resistance_growth_mohm_per_cycle: float = 1e-6
    max_rul_cycles: float = 5_000.0

    bootstrap_samples: int = 300
    bootstrap_seed: int = 42
    bootstrap_block_length: int = 5
    bootstrap_min_valid_samples: int = 20
    interval_level: float = 0.95

    prediction_version: str = BATTERY_PREDICTION_VERSION
    data_generator_version: str = BATTERY_DATA_GENERATOR_VERSION

    def __post_init__(self) -> None:
        for name in (
            "min_charge_cycle_span",
            "resistance_reference_mohm",
            "resistance_high_alert_mohm",
            "resistance_eol_mohm",
            "temperature_high_alert_c",
            "temperature_low_alert_c",
            "voltage_low_alert_v",
            "voltage_high_alert_v",
            "min_resistance_growth_mohm_per_cycle",
            "max_rul_cycles",
            "interval_level",
        ):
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
        if self.min_charge_cycle_span < 0:
            raise ValueError("min_charge_cycle_span must be non-negative")
        if not (0 < self.resistance_reference_mohm < self.resistance_high_alert_mohm < self.resistance_eol_mohm):
            raise ValueError("resistance reference/alert/EOL ordering is invalid")
        if not (BATTERY_TEMP_MIN_C < self.temperature_low_alert_c < self.temperature_high_alert_c <= BATTERY_TEMP_MAX_C):
            raise ValueError("battery temperature alert bounds are invalid")
        if not (0 <= self.voltage_low_alert_v < self.voltage_high_alert_v):
            raise ValueError("voltage alert bounds are invalid")
        if self.min_resistance_growth_mohm_per_cycle < 0:
            raise ValueError("min_resistance_growth_mohm_per_cycle must be non-negative")
        if self.max_rul_cycles <= 0:
            raise ValueError("max_rul_cycles must be positive")
        if not (0.0 < self.interval_level < 1.0):
            raise ValueError("interval_level must be within (0, 1)")
        if self.bootstrap_samples < 1 or self.bootstrap_min_valid_samples < 1 or self.bootstrap_block_length < 1:
            raise ValueError("bootstrap settings must be positive")

    def with_overrides(self, **overrides: object) -> "BatteryConfig":
        return replace(self, **overrides)


def default_battery_config() -> BatteryConfig:
    return BatteryConfig()


__all__ = [
    "BATTERY_DATA_GENERATOR_VERSION",
    "BATTERY_PREDICTION_VERSION",
    "BATTERY_TEMP_MAX_C",
    "BATTERY_TEMP_MIN_C",
    "SOC_MAX_PCT",
    "SOC_MIN_PCT",
    "BatteryConfig",
    "default_battery_config",
]
