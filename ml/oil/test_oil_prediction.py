from datetime import datetime, timedelta, timezone

import pytest

from ml.data.generate_engine_oil_training_data import (
    DEFAULT_OUTPUT_PATH,
    BRAKE_TRAINING_DATA_PATH,
    OilDataConfig,
    generate_engine_oil_dataset,
    write_engine_oil_dataset,
)
from ml.oil.oil_config import OilConfig
from ml.oil.oil_prediction import predict_engine_oil


def make_records(
    n: int = 12,
    *,
    contam_start: float = 1.0,
    contam_step: float = 0.2,
    visc_start: float = 11.5,
    visc_step: float = 0.02,
    cush: float = 0.0,
    temp: float = 95.0,
    pressure: float = 4.0,
) -> list[dict]:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Engine Oil",
            "timestamp": base + timedelta(hours=i),
            "engine_hours": 100.0 + i,
            "mileage": 10000.0 + i * 5.0,
            "oil_temperature_c": temp,
            "oil_viscosity_cst": visc_start - i * visc_step,
            "oil_pressure_bar": pressure,
            "oil_contamination_pct": contam_start + i * contam_step,
        }
        for i in range(n)
    ]


def test_rul_uses_earliest_defensible_driver_and_interval_is_rul_based():
    # contamination margin: 8 - (1 + 11*0.2=3.2) = 4.8, rate 0.2/h -> 24h
    # viscosity margin: 11.5 - 11*0.02=11.28 - 8 = 3.28, loss 0.02/h -> 164h
    records = make_records()
    result = predict_engine_oil(records)
    assert result["prediction_available"] is True
    assert result["status"] == "ok"
    assert result["unit"] == "engine_hours"
    assert result["prediction_value"] == pytest.approx(24.0, abs=0.5)
    assert result["details"]["earliest_limit_drivers"] == ["contamination"]
    interval = result["interval"]
    assert interval is not None
    assert interval["method"] == "moving_block_residual_bootstrap_rul"
    assert interval["valid_samples"] >= 20
    assert 0.0 <= interval["lower"] <= result["prediction_value"] <= interval["upper"]


def test_temperature_and_pressure_flags_do_not_become_degradation_drivers():
    records = make_records(
        contam_start=1.0, contam_step=0.0, visc_start=11.5, visc_step=0.0,
        temp=135.0, pressure=1.0,
    )
    result = predict_engine_oil(records)
    assert result["prediction_available"] is False
    assert result["status"] == "insufficient_data"
    assert result["prediction_value"] is None
    codes = {flag["code"] for flag in result["abnormal_flags"]}
    assert {"temperature_high", "pressure_low"} <= codes
    assert "no_reliable_rul_trend" in result["reasons"]


def test_separate_abnormal_flags_for_contamination_viscosity_temp_pressure():
    records = make_records(
        contam_start=8.5, contam_step=0.0, visc_start=7.5, visc_step=0.0,
        temp=135.0, pressure=7.0,
    )
    result = predict_engine_oil(records)
    codes = {flag["code"] for flag in result["abnormal_flags"]}
    assert {"contamination_service_limit", "viscosity_low", "temperature_high", "pressure_high"} <= codes
    # At service limit both drivers yield zero hours with explicit interval.
    assert result["prediction_available"] is True
    assert result["prediction_value"] == 0.0
    assert result["interval"]["lower"] == 0.0
    assert result["interval"]["upper"] == 0.0


def test_insufficient_data_returns_no_fabricated_value_with_flags():
    result = predict_engine_oil(make_records(3))
    assert result["prediction_available"] is False
    assert result["prediction_value"] is None
    assert "insufficient_readings" in result["reasons"]


def test_negative_viscosity_slope_not_usable():
    records = make_records(contam_step=0.0, visc_step=-0.02)
    result = predict_engine_oil(records)
    assert result["prediction_available"] is False
    assert "no_reliable_rul_trend" in result["reasons"]


def test_custom_thresholds_are_respected():
    cfg = OilConfig(contamination_service_limit_pct=5.0, contamination_warning_pct=3.0)
    records = make_records(contam_start=2.0, contam_step=0.2, visc_step=0.01)
    # latest contam 2 + 11*0.2 = 4.2, margin 0.8 => 4h
    result = predict_engine_oil(records, config=cfg)
    assert result["prediction_value"] == pytest.approx(4.0, abs=0.2)


def test_synthetic_dataset_generator_is_deterministic_and_not_brake_data(tmp_path):
    df1 = generate_engine_oil_dataset(OilDataConfig(runs_per_profile=1, max_steps=20))
    df2 = generate_engine_oil_dataset(OilDataConfig(runs_per_profile=1, max_steps=20))
    assert df1.equals(df2)
    assert len(df1) > 0
    assert "oil_viscosity_cst" in df1.columns
    assert "thickness" not in df1.columns
    out = write_engine_oil_dataset(df1, tmp_path / "oil.csv")
    assert out.exists()
    assert DEFAULT_OUTPUT_PATH.resolve() != BRAKE_TRAINING_DATA_PATH.resolve()
