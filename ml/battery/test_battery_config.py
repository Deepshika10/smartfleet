import pytest

from ml.battery.battery_config import (
    BATTERY_DATA_GENERATOR_VERSION,
    BATTERY_PREDICTION_VERSION,
    BatteryConfig,
    default_battery_config,
)


def test_defaults_are_configurable_and_versioned():
    cfg = default_battery_config()
    assert cfg.prediction_version == BATTERY_PREDICTION_VERSION
    assert cfg.data_generator_version == BATTERY_DATA_GENERATOR_VERSION
    assert cfg.min_usable_readings == 10
    assert cfg.min_charge_cycle_span > 0
    assert cfg.resistance_reference_mohm < cfg.resistance_high_alert_mohm < cfg.resistance_eol_mohm
    overridden = cfg.with_overrides(min_usable_readings=6, min_charge_cycle_span=0.25)
    assert overridden.min_usable_readings == 6
    assert cfg.min_usable_readings == 10


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_usable_readings": 1},
        {"min_charge_cycle_span": -0.1},
        {"resistance_eol_mohm": 40.0},
        {"resistance_reference_mohm": 0.0},
        {"temperature_low_alert_c": 60.0},
        {"voltage_low_alert_v": 500.0},
        {"interval_level": 0.0},
        {"bootstrap_block_length": 0},
    ],
)
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):
        BatteryConfig(**kwargs)
