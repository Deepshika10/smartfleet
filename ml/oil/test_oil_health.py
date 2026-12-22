from datetime import datetime, timedelta, timezone
import math

import pytest

from ml.common.health import HealthStatusThresholds
from ml.oil.oil_config import OilConfig
from ml.oil.oil_health import OilHealthConfig, assess_oil_health


def make_records(
    n: int = 12,
    *,
    contam_start: float = 0.5,
    contam_step: float = 0.1,
    visc_start: float = 11.5,
    visc_step: float = 0.02,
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


def test_healthy_oil_uses_conservative_minimum_margin_and_contamination_driver():
    result = assess_oil_health(make_records())
    # latest contamination 1.6 -> (8 - 1.6) / 8 * 100 = 80.0
    # latest viscosity 11.28 -> (11.28 - 8) / (11.5 - 8) * 100 = 93.71
    assert result["status"] == "ok"
    assert result["health_score"] == pytest.approx(80.0, abs=0.01)
    assert result["health_status"] == "HEALTHY"
    assert result["confidence"] == "HIGH"
    assert result["explanation"]["binding_health_indicator"] == "contamination"
    assert result["degradation"]["available"] is True
    assert result["degradation"]["value"] == pytest.approx(0.1, abs=0.001)
    assert result["degradation"]["metric"] == "oil_contamination_pct"
    assert result["degradation"]["unit"] == "%/engine_hour"
    assert result["degradation"]["details"]["binding_driver"] == "contamination"
    names = {item["name"] for item in result["health_indicators"]}
    assert names == {"contamination_margin", "viscosity_margin"}


def test_oil_warning_and_critical_cases():
    warning = assess_oil_health(make_records(contam_start=5.0, contam_step=0.1))
    # latest 6.1 -> (8 - 6.1) / 8 * 100 = 23.75
    assert warning["health_status"] == "WARNING"
    assert warning["health_score"] == pytest.approx(23.75, abs=0.01)
    assert "contamination_warning" in {f["code"] for f in warning["abnormal_flags"]}

    critical = assess_oil_health(make_records(contam_start=7.7, contam_step=0.1))
    # latest 8.8 >= service limit -> 0 score
    assert critical["health_status"] == "CRITICAL"
    assert critical["health_score"] == 0.0
    assert "contamination_service_limit" in {
        f["code"] for f in critical["abnormal_flags"]
    }


def test_oil_more_critical_margin_wins_and_viscosity_driver_units_are_preserved():
    # contamination 1.6 -> 80%; viscosity 9.3 -> (1.3/3.5)*100 = 37.14%
    visc_binding = assess_oil_health(
        make_records(contam_start=0.5, contam_step=0.1, visc_start=11.5, visc_step=0.2)
    )
    assert visc_binding["health_score"] == pytest.approx(37.14, abs=0.01)
    assert visc_binding["explanation"]["binding_health_indicator"] == "viscosity"
    assert visc_binding["degradation"]["available"] is True
    assert visc_binding["degradation"]["value"] == pytest.approx(0.2, abs=0.001)
    assert visc_binding["degradation"]["metric"] == "oil_viscosity_cst"
    assert visc_binding["degradation"]["unit"] == "cSt/engine_hour"
    assert visc_binding["degradation"]["details"]["binding_driver"] == "viscosity"
    drivers = visc_binding["degradation"]["details"]["drivers"]
    assert drivers["contamination"]["available"] is True
    assert drivers["viscosity"]["available"] is True
    assert drivers["contamination"]["unit"] == "%/engine_hour"
    assert drivers["viscosity"]["unit"] == "cSt/engine_hour"


def test_oil_missing_insufficient_and_invalid_telemetry_are_not_zero_filled():
    for records in ([], make_records(5)):
        result = assess_oil_health(records)
        assert result["status"] == "insufficient_data"
        assert result["health_score"] is None
        assert result["health_status"] == "INSUFFICIENT_DATA"
        assert result["degradation"]["available"] is False
        assert result["degradation"]["value"] is None
        assert "insufficient_readings" in result["reasons"]

    invalid = make_records(13)
    invalid[0]["oil_viscosity_cst"] = None
    invalid[1]["oil_temperature_c"] = math.nan
    invalid[2]["oil_pressure_bar"] = 99.0
    result = assess_oil_health(invalid)
    assert result["status"] == "ok"
    assert result["data_sufficiency"]["accepted_count"] == 10
    assert result["data_sufficiency"]["rejected_count"] == 3
    assert "rejected_records" in result["quality_flags"]
    assert result["confidence"] == "MEDIUM"
    assert result["health_score"] is not None

    bad = make_records(2)
    for record in bad:
        record["oil_contamination_pct"] = -5.0
    unavailable = assess_oil_health(bad)
    assert unavailable["health_score"] is None
    assert "out_of_range:oil_contamination_pct" in unavailable["quality_flags"]

    wrong_type = assess_oil_health(make_records(), component_type="Tire")
    assert wrong_type["status"] == "insufficient_data"
    assert wrong_type["health_score"] is None


def test_oil_temperature_and_pressure_flags_never_become_degradation_drivers():
    flat = assess_oil_health(
        make_records(
            contam_start=1.0,
            contam_step=0.0,
            visc_start=11.5,
            visc_step=0.0,
            temp=135.0,
            pressure=1.0,
        )
    )
    assert flat["status"] == "ok"
    assert flat["health_score"] is not None
    assert flat["degradation"]["available"] is False
    assert flat["degradation"]["value"] is None
    assert flat["degradation"]["reason"] == "no_reliable_degradation_trend"
    assert flat["confidence"] == "LOW"
    codes = {flag["code"] for flag in flat["abnormal_flags"]}
    assert {"temperature_high", "pressure_low"} <= codes
    assert flat["degradation"]["details"]["drivers"]["contamination"]["available"] is False
    assert flat["degradation"]["details"]["drivers"]["viscosity"]["available"] is False
    assert "not automatically treated as degradation-rate drivers" in (
        flat["explanation"]["abnormal_condition_note"]
    )

    # Even with a real contamination trend, extreme temperature/pressure only
    # appear as abnormal flags and do not change the driver set.
    trending = assess_oil_health(
        make_records(temp=135.0, pressure=7.0)
    )
    assert trending["degradation"]["available"] is True
    assert trending["degradation"]["metric"] == "oil_contamination_pct"
    assert set(trending["degradation"]["details"]["drivers"]) == {
        "contamination",
        "viscosity",
    }
    assert {"temperature_high", "pressure_high"} <= {
        flag["code"] for flag in trending["abnormal_flags"]
    }


def test_oil_service_limits_and_status_thresholds_are_configurable():
    records = make_records(contam_start=3.0, contam_step=0.0)
    default = assess_oil_health(records)
    # latest contamination 3.0 -> 62.5% healthy score
    assert default["health_score"] == pytest.approx(62.5, abs=0.01)
    custom_limits = OilConfig(
        contamination_service_limit_pct=5.0, contamination_warning_pct=3.0
    )
    custom = assess_oil_health(records, config=custom_limits)
    # (5 - 3) / 5 * 100 = 40.0
    assert custom["health_score"] == pytest.approx(40.0, abs=0.01)

    strict = assess_oil_health(
        records,
        health_config=OilHealthConfig(
            status_thresholds=HealthStatusThresholds(
                healthy_min=90.0, good_min=80.0, warning_min=70.0
            )
        ),
    )
    assert strict["health_status"] == "CRITICAL"
    with pytest.raises(ValueError):
        OilHealthConfig(status_thresholds="bad")


def test_missing_service_limit_context_returns_insufficient_data():
    cfg = OilConfig()
    object.__setattr__(cfg, "contamination_service_limit_pct", None)
    result = assess_oil_health(make_records(), config=cfg)
    assert result["status"] == "insufficient_data"
    assert result["health_score"] is None
    assert "missing_service_limit_context" in result["reasons"]
    assert result["degradation"]["available"] is False
