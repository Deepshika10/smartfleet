from datetime import datetime, timedelta, timezone
import math

import pytest

from ml.battery.battery_config import BatteryConfig
from ml.battery.battery_health import BatteryHealthConfig, assess_battery_health
from ml.battery.battery_prediction import predict_battery
from ml.common.health import HealthStatusThresholds


def make_records(
    n: int = 12,
    *,
    res_start: float = 45.0,
    res_step: float = 0.2,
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


def test_healthy_battery_uses_resistance_indicator_and_growth_rate_units():
    records = make_records()
    result = assess_battery_health(records)
    # latest resistance 47.2; (80 - 47.2) / (80 - 45) * 100 = 93.71
    assert result["status"] == "ok"
    assert result["health_score"] == pytest.approx(93.71, abs=0.01)
    assert result["health_status"] == "HEALTHY"
    assert result["confidence"] == "HIGH"
    # 0.2 mOhm per 0.2 EFC = 1.0 mOhm/EFC
    assert result["degradation"]["available"] is True
    assert result["degradation"]["value"] == pytest.approx(1.0, abs=0.001)
    assert result["degradation"]["metric"] == "internal_resistance_mohm"
    assert result["degradation"]["unit"] == "mΩ/EFC"
    assert result["degradation"]["basis"] == "theil_sen_resistance_growth"
    # Matches the existing prediction health indicator formula.
    predicted = predict_battery(records)
    assert result["health_score"] == pytest.approx(
        predicted["details"]["resistance_health_indicator_pct"], abs=0.01
    )


def test_battery_warning_and_critical_cases():
    warning = assess_battery_health(make_records(res_start=71.0, res_step=0.1))
    # latest 72.1 -> (80 - 72.1) / 35 * 100 = 22.57
    assert warning["health_status"] == "WARNING"
    assert warning["health_score"] == pytest.approx(22.57, abs=0.01)

    critical = assess_battery_health(make_records(res_start=79.0, res_step=0.1))
    # latest 80.1 >= 80 EOL -> 0
    assert critical["health_status"] == "CRITICAL"
    assert critical["health_score"] == 0.0
    assert "resistance_eol_reached" in {
        flag["code"] for flag in critical["abnormal_flags"]
    }

    good = assess_battery_health(make_records(res_start=64.0, res_step=0.1))
    assert good["health_status"] == "GOOD"


def test_battery_resistance_health_is_explicitly_not_capacity_soh():
    result = assess_battery_health(make_records())
    indicator = result["health_indicators"][0]
    assert indicator["name"] == "resistance_health_indicator_pct"
    assert indicator["value"] == result["health_score"]
    assert indicator["capacity_soh_available"] is False
    assert "Not capacity-based State of Health" in indicator["note"]
    assert result["details"]["capacity_soh_available"] is False
    assert result["explanation"]["capacity_soh_available"] is False
    assert "NOT capacity-based State of Health" in result["explanation"]["summary"]
    assert "soh" not in result
    assert "capacity_soh_pct" not in result
    assert any("NOT capacity-based State of Health" in item for item in result["assumptions"])


def test_battery_missing_insufficient_and_invalid_telemetry_never_fabricate_zero():
    for records in ([], make_records(5)):
        result = assess_battery_health(records)
        assert result["status"] == "insufficient_data"
        assert result["health_score"] is None
        assert result["health_status"] == "INSUFFICIENT_DATA"
        assert result["degradation"]["available"] is False
        assert result["degradation"]["value"] is None
        assert "insufficient_readings" in result["reasons"]

    invalid = make_records(13)
    invalid[0]["state_of_charge_pct"] = None
    invalid[1]["battery_temperature_c"] = math.nan
    invalid[2]["internal_resistance_mohm"] = 0.0
    result = assess_battery_health(invalid)
    assert result["status"] == "ok"
    assert result["data_sufficiency"]["accepted_count"] == 10
    assert result["data_sufficiency"]["rejected_count"] == 3
    assert "non_positive:internal_resistance_mohm" in result["quality_flags"]
    assert result["confidence"] == "MEDIUM"
    assert result["health_score"] is not None

    bad = make_records(2)
    for record in bad:
        record["internal_resistance_mohm"] = -1.0
    unavailable = assess_battery_health(bad)
    assert unavailable["status"] == "insufficient_data"
    assert unavailable["health_score"] is None


def test_battery_unavailable_degradation_for_flat_or_decreasing_resistance():
    flat = assess_battery_health(make_records(res_start=60.0, res_step=0.0))
    assert flat["status"] == "ok"
    assert flat["health_score"] == pytest.approx(57.14, abs=0.01)
    assert flat["health_status"] == "GOOD"
    assert flat["degradation"]["available"] is False
    assert flat["degradation"]["value"] is None
    assert flat["degradation"]["reason"] == "insufficient_resistance_growth_trend"
    assert "insufficient_resistance_growth_trend" in flat["quality_flags"]
    assert flat["confidence"] == "LOW"

    decreasing = assess_battery_health(make_records(res_step=-0.1))
    assert decreasing["degradation"]["available"] is False
    assert decreasing["degradation"]["value"] is None


def test_battery_condition_flags_are_separate_from_health_and_degradation():
    baseline = assess_battery_health(make_records())
    flagged = assess_battery_health(
        make_records(res_start=70.0, res_step=0.1, temp=50.0, voltage=300.0)
    )
    codes = {flag["code"] for flag in flagged["abnormal_flags"]}
    assert {"temperature_high", "voltage_low", "resistance_high"} <= codes

    # Same resistance profile but different temperature/voltage gives identical
    # health score and degradation rate; only condition flags differ.
    same_profile = assess_battery_health(
        make_records(res_start=70.0, res_step=0.1, temp=25.0, voltage=390.0)
    )
    assert flagged["health_score"] == same_profile["health_score"]
    assert flagged["degradation"]["value"] == same_profile["degradation"]["value"]
    assert "temperature_high" not in {
        flag["code"] for flag in same_profile["abnormal_flags"]
    }
    assert baseline["status"] == "ok"

    cold = assess_battery_health(make_records(temp=-5.0, voltage=450.0))
    cold_codes = {flag["code"] for flag in cold["abnormal_flags"]}
    assert {"temperature_low", "voltage_high"} <= cold_codes


def test_battery_thresholds_and_status_bands_are_configurable():
    records = make_records()
    custom_cfg = BatteryConfig(resistance_eol_mohm=70.0)
    custom = assess_battery_health(records, config=custom_cfg)
    # (70 - 47.2) / (70 - 45) * 100 = 91.2 vs default 93.71
    assert custom["health_score"] == pytest.approx(91.2, abs=0.01)

    strict = assess_battery_health(
        records,
        health_config=BatteryHealthConfig(
            status_thresholds=HealthStatusThresholds(
                healthy_min=99.0, good_min=95.0, warning_min=90.0
            )
        ),
    )
    assert strict["health_status"] == "WARNING"
    with pytest.raises(ValueError):
        BatteryHealthConfig(status_thresholds=None)
