import pytest

from ml.oil.oil_config import (
    OIL_DATA_GENERATOR_VERSION,
    OIL_PREDICTION_VERSION,
    OilConfig,
    default_oil_config,
)


def test_defaults_are_configurable_and_versioned():
    cfg = default_oil_config()
    assert cfg.prediction_version == OIL_PREDICTION_VERSION
    assert cfg.data_generator_version == OIL_DATA_GENERATOR_VERSION
    assert cfg.min_usable_readings == 10
    assert cfg.min_engine_hours_span == 5.0
    assert cfg.contamination_warning_pct < cfg.contamination_service_limit_pct
    assert cfg.viscosity_service_limit_cst <= cfg.viscosity_low_alert_cst < cfg.viscosity_nominal_cst
    overridden = cfg.with_overrides(min_usable_readings=6, min_engine_hours_span=2.0)
    assert overridden.min_usable_readings == 6
    assert overridden.min_engine_hours_span == 2.0
    assert cfg.min_usable_readings == 10


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_usable_readings": 1},
        {"min_engine_hours_span": -1.0},
        {"contamination_warning_pct": 9.0},
        {"viscosity_low_alert_cst": 20.0},
        {"interval_level": 1.2},
        {"bootstrap_block_length": 0},
    ],
)
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):
        OilConfig(**kwargs)
