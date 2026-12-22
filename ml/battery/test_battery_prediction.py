from datetime import datetime, timedelta, timezone

import pytest

from ml.battery.battery_config import BatteryConfig
from ml.battery.battery_prediction import predict_battery
from ml.data.generate_battery_training_data import (
    BRAKE_TRAINING_DATA_PATH,
    DEFAULT_OUTPUT_PATH,
    BatteryDataConfig,
    generate_battery_dataset,
    write_battery_dataset,
)


def make_records(
    n: int = 12,
    *,
    res_start: float = 45.0,
    res_step: float = 0.5,
    cycle_step: float = 0.2,
    temp: float = 25.0,
    voltage: float = 390.0,
    soc: float = 80.0,
) -> list[dict]:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Battery",
            "timestamp": base + timedelta(hours=i),
            "charge_cycles": 100.0 + i * cycle_step,
            "mileage": 10000.0 + i * 5.0,
            "state_of_charge_pct": soc,
            "battery_temperature_c": temp,
            "internal_resistance_mohm": res_start + i * res_step,
            "voltage_v": voltage,
        }
        for i in range(n)
    ]


def test_rul_cycles_and_resistance_health_indicator_are_reported():
    # latest resistance 45 + 11*0.5 = 50.5; margin to 80 = 29.5; slope 2.5 per cycle -> 11.8 cycles
    records = make_records()
    result = predict_battery(records)
    assert result["prediction_available"] is True
    assert result["status"] == "ok"
    assert result["unit"] == "charge_cycles"
    assert result["prediction_value"] == pytest.approx(11.8, abs=0.2)
    assert "resistance_health_indicator_pct" in result["details"]
    assert result["details"]["health_indicator"]["name"] == "resistance_health_indicator_pct"
    assert result["details"]["health_indicator"]["capacity_soh_available"] is False
    # Explicitly ensure no capacity-based SOH field is exposed.
    assert "soh" not in result["details"]
    interval = result["interval"]
    assert interval["method"] == "moving_block_residual_bootstrap_rul"
    assert interval["valid_samples"] >= 20
    assert 0.0 <= interval["lower"] <= result["prediction_value"] <= interval["upper"]


def test_resistance_eol_threshold_reached_returns_zero():
    records = make_records(res_start=79.0, res_step=0.2)
    result = predict_battery(records)
    assert result["prediction_available"] is True
    assert result["prediction_value"] == 0.0
    assert result["details"]["resistance_health_indicator_pct"] == 0.0
    codes = {flag["code"] for flag in result["abnormal_flags"]}
    assert "resistance_eol_reached" in codes


def test_abnormal_flags_for_temperature_voltage_resistance():
    records = make_records(
        res_start=70.0, res_step=0.1, temp=50.0, voltage=300.0, soc=20.0,
    )
    result = predict_battery(records)
    codes = {flag["code"] for flag in result["abnormal_flags"]}
    assert {"temperature_high", "voltage_low", "resistance_high"} <= codes

    cold = make_records(temp=-5.0, voltage=450.0)
    codes2 = {flag["code"] for flag in predict_battery(cold)["abnormal_flags"]}
    assert "temperature_low" in codes2
    assert "voltage_high" in codes2


def test_insufficient_data_and_missing_degradation_trend_return_no_value():
    few = predict_battery(make_records(3))
    assert few["prediction_available"] is False
    assert few["prediction_value"] is None
    assert "insufficient_readings" in few["reasons"]

    flat = predict_battery(make_records(res_start=55.0, res_step=0.0))
    assert flat["prediction_available"] is False
    assert flat["prediction_value"] is None
    assert "insufficient_resistance_growth_trend" in flat["reasons"]
    # Health indicator can still be computed as context without a fabricated RUL.
    assert "resistance_health_indicator_pct" in flat["details"]


def test_custom_thresholds_and_span_are_configurable():
    cfg = BatteryConfig(min_charge_cycle_span=0.5, resistance_eol_mohm=70.0)
    records = make_records(cycle_step=0.2)  # span 2.2 EFC
    result = predict_battery(records, config=cfg)
    assert result["prediction_available"] is True
    narrow = predict_battery(make_records(cycle_step=0.01), config=cfg)
    assert narrow["prediction_available"] is False
    assert "insufficient_charge_cycle_span" in narrow["reasons"]


def test_synthetic_dataset_generator_is_deterministic_and_validates_min_efc_span(tmp_path):
    cfg = BatteryDataConfig(runs_per_profile=1, max_steps=25)
    df1 = generate_battery_dataset(cfg)
    df2 = generate_battery_dataset(cfg)
    assert df1.equals(df2)
    assert "internal_resistance_mohm" in df1.columns
    assert "thickness" not in df1.columns
    spans = df1.groupby("run_id")["charge_cycles"].agg(lambda s: s.max() - s.min())
    assert spans.min() > BatteryConfig().min_charge_cycle_span
    out = write_battery_dataset(df1, tmp_path / "battery.csv")
    assert out.exists()
    assert DEFAULT_OUTPUT_PATH.resolve() != BRAKE_TRAINING_DATA_PATH.resolve()
