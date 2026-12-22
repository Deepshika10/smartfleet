from datetime import datetime, timedelta, timezone

import pytest

from ml.tire.tire_config import TireConfig
from ml.tire.tire_prediction import predict_tire_rul


def make_records(
    n: int = 12,
    *,
    start_tread: float = 8.0,
    tread_step: float = -0.05,
    mileage_step: float = 10.0,
    pressure: float = 32.0,
    temp: float = 25.0,
    alignment: str = "OK",
) -> list[dict]:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Tire",
            "timestamp": base + timedelta(hours=i),
            "mileage": 1000.0 + i * mileage_step,
            "tread_depth_mm": start_tread + i * tread_step,
            "tire_pressure_psi": pressure,
            "tire_temperature_c": temp,
            "alignment_status": alignment,
        }
        for i in range(n)
    ]


def test_tire_rul_matches_wear_rate_projection_and_bootstrap_rul_interval():
    records = make_records()
    # tread loss 0.05 mm per 10 km = 5 mm / 1000 km.
    # latest tread 8 - 11*0.05 = 7.45; margin to 1.6 = 5.85 mm -> 1170 km
    result = predict_tire_rul(records)
    assert result["prediction_available"] is True
    assert result["status"] == "ok"
    assert result["unit"] == "km"
    assert result["prediction_value"] == pytest.approx(1170.0, abs=1.0)
    assert result["details"]["wear_rate_mm_per_1000km"] == pytest.approx(5.0, abs=0.01)
    interval = result["interval"]
    assert interval is not None
    assert interval["method"] == "moving_block_residual_bootstrap_rul"
    assert interval["valid_samples"] >= 20
    assert 0.0 <= interval["lower"] <= result["prediction_value"] <= interval["upper"]
    assert "recent_condition_breakdown" in result["explanation"]


def test_threshold_reached_returns_zero_and_capped_rul_flagged():
    hit = predict_tire_rul(make_records(start_tread=2.0, tread_step=-0.05))
    assert hit["prediction_available"] is True
    assert hit["prediction_value"] == 0.0
    assert hit["interval"]["lower"] == 0.0
    assert "tread_threshold_reached" in hit["quality_flags"]

    slow = predict_tire_rul(make_records(n=12, mileage_step=5.0, tread_step=-0.001))
    # wear 0.001/5km = 0.2mm/1000km, margin ~7.39mm -> 36950 km
    assert slow["prediction_available"] is True
    assert slow["prediction_value"] > 0

    capped = predict_tire_rul(
        make_records(n=12, mileage_step=10.0, tread_step=-0.0001),
        config=TireConfig(max_rul_km=1000.0),
    )
    assert capped["prediction_value"] == 1000.0
    assert "rul_capped" in capped["quality_flags"]


def test_duplicate_mileage_collapsed_and_non_monotonic_excluded():
    records = make_records()
    # Duplicate mileage point with different tread is averaged, not independent evidence.
    dup = dict(records[5])
    dup["tread_depth_mm"] = records[5]["tread_depth_mm"] - 0.5
    records_dup = records[:6] + [dup] + records[6:]
    result = predict_tire_rul(records_dup)
    assert result["prediction_available"] is True
    assert "duplicate_mileage_collapsed" in result["quality_flags"]
    assert result["details"]["duplicate_mileage_collapsed"] >= 1

    records_nonmono = list(records)
    records_nonmono[-1] = dict(records_nonmono[-1], mileage=1050.0)
    result2 = predict_tire_rul(records_nonmono)
    assert result2["prediction_available"] is True
    assert "non_monotonic_mileage_excluded" in result2["quality_flags"]


def test_insufficient_wear_signal_returns_no_prediction():
    flat = predict_tire_rul(make_records(tread_step=0.0))
    assert flat["prediction_available"] is False
    assert flat["prediction_value"] is None
    assert "insufficient_wear_signal" in flat["reasons"]

    increasing = predict_tire_rul(make_records(tread_step=0.01))
    assert increasing["prediction_available"] is False
    assert increasing["prediction_value"] is None


def test_insufficient_readings_or_span_returns_structured_status():
    few = predict_tire_rul(make_records(4))
    assert few["prediction_available"] is False
    assert few["prediction_value"] is None
    assert "insufficient_readings" in few["reasons"]

    narrow = predict_tire_rul(make_records(mileage_step=1.0))
    assert narrow["prediction_available"] is False
    assert "insufficient_mileage_span" in narrow["reasons"]


def test_condition_breakdown_reflects_pressure_temperature_alignment():
    records = make_records(pressure=26.0, temp=50.0, alignment="MISALIGNED")
    result = predict_tire_rul(records)
    breakdown = result["explanation"]["recent_condition_breakdown"]
    assert breakdown["underinflation_exposure_fraction"] == 1.0
    assert breakdown["elevated_temperature_exposure_fraction"] == 1.0
    assert breakdown["alignment_misaligned_fraction"] == 1.0
    assert breakdown["mean_pressure_deviation_psi"] == pytest.approx(-6.0)
