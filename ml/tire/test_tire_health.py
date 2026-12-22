from datetime import datetime, timedelta, timezone
import math

import pytest

from ml.common.health import HealthStatusThresholds
from ml.tire.tire_config import TireConfig
from ml.tire.tire_health import TireHealthConfig, assess_tire_health


def make_records(
    n: int = 12,
    *,
    start_tread: float = 7.0,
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


def test_healthy_tire_score_and_wear_degradation_rate_with_units():
    result = assess_tire_health(make_records())
    assert result["status"] == "ok"
    assert result["confidence"] == "HIGH"
    # latest tread 6.45 mm; (6.45 - 1.6) / (8.0 - 1.6) * 100 = 75.78
    assert result["health_score"] == pytest.approx(75.78, abs=0.01)
    assert result["health_status"] == "HEALTHY"
    # 0.05 mm per 10 km => 5.0 mm / 1000 km
    assert result["degradation"]["available"] is True
    assert result["degradation"]["value"] == pytest.approx(5.0, abs=0.01)
    assert result["degradation"]["metric"] == "tread_depth_mm"
    assert result["degradation"]["unit"] == "mm/1000km"
    assert result["degradation"]["basis"] == "theil_sen_tread_wear"
    indicator = result["health_indicators"][0]
    assert indicator["name"] == "tread_margin_mm"
    assert indicator["value"] == pytest.approx(4.85, abs=0.01)
    assert result["data_provenance"] == "persisted_vehicle_telemetry"


def test_warning_and_critical_tire_cases():
    warning = assess_tire_health(make_records(start_tread=3.5, tread_step=-0.05))
    # latest 2.95 mm -> 21.09 score and at/below 3.0 warning threshold
    assert warning["health_status"] == "WARNING"
    assert warning["health_score"] == pytest.approx(21.09, abs=0.01)
    assert "tread_warning_threshold_reached" in {
        f["code"] for f in warning["abnormal_flags"]
    }

    critical = assess_tire_health(make_records(start_tread=2.0, tread_step=-0.05))
    assert critical["health_status"] == "CRITICAL"
    assert critical["health_score"] == 0.0
    assert "tread_safe_threshold_reached" in {
        f["code"] for f in critical["abnormal_flags"]
    }


def test_tire_thresholds_reference_and_status_bands_are_configurable():
    records = make_records(start_tread=6.0, tread_step=-0.05)
    default = assess_tire_health(records)
    wider_ref = assess_tire_health(
        records, health_config=TireHealthConfig(reference_tread_depth_mm=10.0)
    )
    assert wider_ref["health_score"] < default["health_score"]
    assert wider_ref["explanation"]["reference_tread_depth_mm"] == 10.0

    strict = assess_tire_health(
        records,
        health_config=TireHealthConfig(
            status_thresholds=HealthStatusThresholds(
                healthy_min=99.0, good_min=90.0, warning_min=80.0
            )
        ),
    )
    assert strict["health_status"] == "CRITICAL"

    with pytest.raises(ValueError):
        assess_tire_health(
            records,
            health_config=TireHealthConfig(reference_tread_depth_mm=2.5),
        )
    with pytest.raises(ValueError):
        TireHealthConfig(reference_tread_depth_mm=0.0)


def test_missing_insufficient_and_invalid_tire_telemetry_never_fabricates_zero():
    for records in ([], make_records(5)):
        result = assess_tire_health(records)
        assert result["status"] == "insufficient_data"
        assert result["health_score"] is None
        assert result["health_status"] == "INSUFFICIENT_DATA"
        assert result["confidence"] is None
        assert result["degradation"]["available"] is False
        assert result["degradation"]["value"] is None
        assert "insufficient_readings" in result["reasons"]

    invalid = make_records(12)
    invalid[0]["tread_depth_mm"] = math.nan
    invalid[1]["tire_pressure_psi"] = "not-a-number"
    result = assess_tire_health(invalid)
    assert result["status"] == "ok"
    assert result["data_sufficiency"]["accepted_count"] == 10
    assert result["data_sufficiency"]["rejected_count"] == 2
    assert "rejected_records" in result["quality_flags"]
    assert result["confidence"] == "MEDIUM"
    assert result["health_score"] is not None

    all_invalid = make_records(3)
    for record in all_invalid:
        record["tread_depth_mm"] = None
    unavailable = assess_tire_health(all_invalid)
    assert unavailable["status"] == "insufficient_data"
    assert unavailable["health_score"] is None
    assert "missing:tread_depth_mm" in unavailable["quality_flags"]

    wrong_type = assess_tire_health(make_records(), component_type="Engine Oil")
    assert wrong_type["status"] == "insufficient_data"
    assert wrong_type["health_score"] is None


def test_unavailable_tire_degradation_for_flat_or_increasing_tread():
    flat = assess_tire_health(make_records(tread_step=0.0))
    assert flat["status"] == "ok"
    assert flat["health_score"] is not None
    assert flat["health_status"] == "HEALTHY"
    assert flat["degradation"]["available"] is False
    assert flat["degradation"]["value"] is None
    assert flat["degradation"]["reason"] == "insufficient_wear_signal"
    assert "non_positive_wear_signal" in flat["quality_flags"]
    assert flat["confidence"] == "LOW"

    increasing = assess_tire_health(make_records(tread_step=0.01))
    assert increasing["degradation"]["available"] is False
    assert increasing["degradation"]["value"] is None


def test_tire_condition_flags_are_separate_and_explanation_is_non_causal():
    baseline = assess_tire_health(make_records())
    flagged = assess_tire_health(
        make_records(pressure=26.0, temp=90.0, alignment="MISALIGNED")
    )
    codes = {flag["code"] for flag in flagged["abnormal_flags"]}
    assert {"tire_pressure_low", "tire_temperature_high", "alignment_misaligned"} <= codes
    # Condition indicators do not alter health score or degradation rate.
    assert flagged["health_score"] == baseline["health_score"]
    assert flagged["degradation"]["value"] == baseline["degradation"]["value"]
    assert flagged["explanation"]["heuristic_non_causal"] is True
    assert flagged["explanation"]["causal_interpretation"] == "not_causal"
    assert "separate condition indicators" in flagged["explanation"]["condition_note"]
    assert any("non-causal" in item for item in flagged["assumptions"])
    breakdown = flagged["explanation"]["recent_condition_breakdown"]
    assert breakdown["underinflation_exposure_fraction"] == 1.0
    assert breakdown["alignment_misaligned_fraction"] == 1.0

    normal = assess_tire_health(make_records(alignment="SUSPECT", pressure=40.0))
    assert "alignment_suspect" in {f["code"] for f in normal["abnormal_flags"]}
    assert "tire_pressure_high" in {f["code"] for f in normal["abnormal_flags"]}


def test_tire_duplicate_mileage_collapsed_and_custom_min_reading_config():
    records = make_records()
    dup = dict(records[5])
    dup["tread_depth_mm"] = records[5]["tread_depth_mm"] - 0.5
    result = assess_tire_health(records[:6] + [dup] + records[6:])
    assert result["degradation"]["available"] is True
    assert "duplicate_mileage_collapsed" in result["quality_flags"]

    cfg = TireConfig(min_usable_readings=4, min_mileage_span_km=10.0)
    few = assess_tire_health(make_records(5), config=cfg)
    assert few["status"] == "ok"
    assert few["health_score"] is not None
