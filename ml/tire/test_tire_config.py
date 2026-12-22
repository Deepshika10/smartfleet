from dataclasses import FrozenInstanceError
import importlib.util
from pathlib import Path

import pytest

from ml.tire.tire_config import (
    ALIGNMENT_STATES,
    PRESSURE_MAX_PSI,
    PRESSURE_MIN_PSI,
    TEMPERATURE_MAX_C,
    TEMPERATURE_MIN_C,
    TIRE_DATASET_SCHEMA_VERSION,
    TIRE_DATA_GENERATOR_VERSION,
    TIRE_PREDICTION_VERSION,
    TREAD_MAX_MM,
    TREAD_MIN_MM,
    TireConfig,
    default_tire_config,
)


def test_default_thresholds_and_assumptions():
    cfg = default_tire_config()
    assert cfg.min_safe_tread_mm == 1.6
    assert cfg.warning_tread_mm == 3.0
    assert cfg.reference_pressure_psi == 32.0
    assert cfg.pressure_low_alert_psi < cfg.reference_pressure_psi
    assert cfg.pressure_high_alert_psi > cfg.reference_pressure_psi
    assert cfg.reference_temperature_min_c < cfg.reference_temperature_max_c
    assert cfg.temperature_alert_c >= cfg.reference_temperature_max_c
    assert cfg.min_usable_readings == 10
    assert cfg.min_mileage_span_km == 50.0
    assert cfg.max_rul_km > 0
    assert cfg.prediction_version == TIRE_PREDICTION_VERSION
    assert cfg.data_generator_version == TIRE_DATA_GENERATOR_VERSION
    assert cfg.dataset_schema_version == TIRE_DATASET_SCHEMA_VERSION
    assert ALIGNMENT_STATES == ("OK", "SUSPECT", "MISALIGNED")


def test_config_is_immutable_and_supports_validated_overrides():
    cfg = default_tire_config()
    with pytest.raises(FrozenInstanceError):
        cfg.min_safe_tread_mm = 2.0  # type: ignore[misc]

    updated = cfg.with_overrides(
        min_safe_tread_mm=2.0,
        warning_tread_mm=4.0,
        reference_pressure_psi=35.0,
        pressure_low_alert_psi=30.0,
        pressure_high_alert_psi=40.0,
        min_usable_readings=5,
        min_mileage_span_km=25.0,
        max_rul_km=50_000.0,
    )
    assert updated.min_safe_tread_mm == 2.0
    assert updated.warning_tread_mm == 4.0
    assert updated.reference_pressure_psi == 35.0
    assert updated.min_usable_readings == 5
    assert updated.max_rul_km == 50_000.0
    # Original unchanged.
    assert cfg.min_safe_tread_mm == 1.6


def test_config_rejects_invalid_values():
    cfg = default_tire_config()
    with pytest.raises(ValueError):
        cfg.with_overrides(min_safe_tread_mm=-0.1)
    with pytest.raises(ValueError):
        cfg.with_overrides(min_safe_tread_mm=3.5, warning_tread_mm=3.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(pressure_low_alert_psi=40.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(reference_temperature_min_c=40.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(temperature_alert_c=10.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(min_usable_readings=0)
    with pytest.raises(ValueError):
        cfg.with_overrides(min_mileage_span_km=-1.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(max_rul_km=0.0)
    with pytest.raises(ValueError):
        cfg.with_overrides(min_safe_tread_mm=float("nan"))
    with pytest.raises(ValueError):
        cfg.with_overrides(prediction_version="  ")


def test_physical_bounds_match_backend_tire_validation_constants():
    schema_path = Path(__file__).resolve().parents[2] / "backend" / "app" / "schemas" / "tire.py"
    spec = importlib.util.spec_from_file_location("_smartfleet_tire_schema", schema_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert (TREAD_MIN_MM, TREAD_MAX_MM) == (module.TREAD_MIN_MM, module.TREAD_MAX_MM)
    assert (PRESSURE_MIN_PSI, PRESSURE_MAX_PSI) == (
        module.PRESSURE_MIN_PSI,
        module.PRESSURE_MAX_PSI,
    )
    assert (TEMPERATURE_MIN_C, TEMPERATURE_MAX_C) == (
        module.TEMP_MIN_C,
        module.TEMP_MAX_C,
    )
    assert ALIGNMENT_STATES == tuple(module.ALIGNMENT_STATES)
    cfg = TireConfig()
    assert cfg.tread_min_mm == module.TREAD_MIN_MM
    assert cfg.tread_max_mm == module.TREAD_MAX_MM
    assert cfg.pressure_min_psi == module.PRESSURE_MIN_PSI
    assert cfg.pressure_max_psi == module.PRESSURE_MAX_PSI
    assert cfg.temperature_min_c == module.TEMP_MIN_C
    assert cfg.temperature_max_c == module.TEMP_MAX_C
