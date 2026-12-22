"""Tests for the pure prediction-to-health context adapter."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
import json
import math

import numpy as np
import pytest

from ml.battery.battery_health import assess_battery_health
from ml.common.health import degradation_state, unavailable_health_result
from ml.common.health_context import (
    BRAKE_FAILURE_HORIZON_DAYS,
    NON_BRAKE_FAILURE_REASON,
    build_health_context,
    canonical_rul_unit,
    normalize_failure_probability,
    normalize_prediction,
)
from ml.oil.oil_health import assess_oil_health
from ml.tire.tire_health import assess_tire_health


def tire_records():
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Tire",
            "timestamp": base + timedelta(hours=i),
            "mileage": 1000.0 + i * 10.0,
            "tread_depth_mm": 7.0 - i * 0.05,
            "tire_pressure_psi": 32.0,
            "tire_temperature_c": 25.0,
            "alignment_status": "OK",
        }
        for i in range(12)
    ]


def oil_records():
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Engine Oil",
            "timestamp": base + timedelta(hours=i),
            "engine_hours": 100.0 + i,
            "mileage": 10000.0 + i * 5.0,
            "oil_temperature_c": 95.0,
            "oil_viscosity_cst": 11.5 - i * 0.02,
            "oil_pressure_bar": 4.0,
            "oil_contamination_pct": 0.5 + i * 0.1,
        }
        for i in range(12)
    ]


def battery_records():
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Battery",
            "timestamp": base + timedelta(hours=i),
            "charge_cycles": 100.0 + i * 0.2,
            "mileage": 10000.0 + i * 5.0,
            "state_of_charge_pct": 80.0,
            "battery_temperature_c": 25.0,
            "internal_resistance_mohm": 45.0 + i * 0.2,
            "voltage_v": 390.0,
        }
        for i in range(12)
    ]


def generic_prediction(
    component_type: str,
    value: float,
    unit: str,
    *,
    interval=None,
    status: str = "ok",
    available: bool = True,
):
    return {
        "component_type": component_type,
        "status": status,
        "prediction_available": available,
        "prediction_value": value if available else None,
        "unit": unit,
        "interval": interval,
        "data_sufficiency": {"accepted_count": 12},
        "quality_flags": [],
        "reasons": [],
        "model": {"name": f"{component_type}_model", "version": 1},
        "explanation": {"summary": "source explanation"},
        "abnormal_flags": [],
        "details": {"source_detail": 1},
        "assumptions": ["source assumption"],
        "data_provenance": "persisted_vehicle_telemetry",
        "uses_generated_training_data": False,
        "synthetic_data_caveat": "synthetic caveat",
    }


# ---------------------------------------------------------------------------
# Units and generic component mappings
# ---------------------------------------------------------------------------


def test_canonical_rul_unit_for_all_components_and_validation():
    assert canonical_rul_unit("Brake Pad") == "days"
    assert canonical_rul_unit("Tire") == "km"
    assert canonical_rul_unit("Engine Oil") == "engine_hours"
    assert canonical_rul_unit("Battery") == "charge_cycles"
    assert canonical_rul_unit(" Tire ") == "km"

    for bad in ("", "   ", None, "Unknown", 123):
        with pytest.raises(ValueError):
            canonical_rul_unit(bad)


@pytest.mark.parametrize(
    "component_type,health_result,value,unit",
    [
        ("Tire", assess_tire_health(tire_records()), 1170.0, "km"),
        ("Engine Oil", assess_oil_health(oil_records()), 42.5, "engine_hours"),
        ("Battery", assess_battery_health(battery_records()), 60.0, "charge_cycles"),
    ],
)
def test_complete_context_preserves_health_prediction_native_unit_and_metadata(
    component_type, health_result, value, unit
):
    interval = {
        "lower": value - 10.0,
        "upper": value + 10.0,
        "level": 0.95,
        "method": "moving_block_residual_bootstrap_rul",
        "valid_samples": 250,
    }
    prediction = generic_prediction(component_type, value, unit, interval=interval)

    context = build_health_context(
        component_type=component_type,
        health_result=health_result,
        prediction_result=prediction,
    )

    assert context["context_status"] == "complete"
    assert context["health"]["available"] is True
    assert context["health"]["health_score"] == health_result["health_score"]
    assert context["health"]["health_status"] == health_result["health_status"]
    assert context["health"]["confidence"] == health_result["confidence"]
    assert context["health"]["degradation"] == health_result["degradation"]
    assert context["health"]["details"] == health_result["details"]

    pred = context["prediction"]
    assert pred["available"] is True
    assert pred["status"] == "available"
    assert pred["value"] == value
    assert pred["unit"] == unit
    assert pred["is_zero"] is False
    assert pred["interval"] == interval
    assert pred["uncertainty"] is None
    assert pred["failure_probability"]["available"] is False
    assert pred["failure_probability"]["reason"] == NON_BRAKE_FAILURE_REASON
    assert pred["failure_probability"]["value"] is None
    assert pred["failure_probability"]["horizon"] is None
    assert pred["model"] == {"name": f"{component_type}_model", "version": 1}
    assert pred["data_sufficiency"] == {"accepted_count": 12}
    assert pred["explanation"] == {"summary": "source explanation"}
    assert pred["details"] == {"source_detail": 1}
    assert pred["assumptions"] == ["source assumption"]
    assert pred["data_provenance"] == "persisted_vehicle_telemetry"
    assert context["data_provenance"] == "persisted_vehicle_telemetry"
    assert "Prediction availability does not modify" in context["explanation"]["integration_note"]


def test_health_only_when_prediction_unavailable_does_not_erase_health():
    health = assess_tire_health(tire_records())
    prediction = generic_prediction(
        "Tire", None, "km", status="insufficient_data", available=False
    )
    prediction["reasons"] = ["insufficient_mileage_span"]
    prediction["quality_flags"] = ["insufficient_mileage_span"]

    context = build_health_context(
        component_type="Tire",
        health_result=health,
        prediction_result=prediction,
    )

    assert context["context_status"] == "health_only"
    assert context["health"]["health_score"] == health["health_score"]
    assert context["health"]["health_status"] == health["health_status"]
    assert context["health"]["confidence"] == health["confidence"]
    assert context["health"]["degradation"] == health["degradation"]
    assert context["prediction"]["available"] is False
    assert context["prediction"]["value"] is None
    assert context["prediction"]["interval"] is None
    assert "insufficient_mileage_span" in context["prediction"]["reasons"]
    assert "insufficient_mileage_span" in context["prediction"]["quality_flags"]
    assert "insufficient_mileage_span" in context["data_gaps"]


def test_prediction_only_when_health_unavailable_keeps_prediction_and_no_fabricated_health():
    unavailable_health = unavailable_health_result(
        component_type="Engine Oil",
        reasons=["insufficient_readings"],
        quality_flags=["insufficient_readings"],
        data_sufficiency={"accepted_count": 0},
        explanation={"summary": "missing"},
    )
    prediction = generic_prediction("Engine Oil", 120.0, "engine_hours")

    context = build_health_context(
        component_type="Engine Oil",
        health_result=unavailable_health,
        prediction_result=prediction,
    )

    assert context["context_status"] == "prediction_only"
    assert context["health"]["available"] is False
    assert context["health"]["health_score"] is None
    assert context["health"]["health_status"] == "INSUFFICIENT_DATA"
    assert context["health"]["confidence"] is None
    assert context["health"]["degradation"]["available"] is False
    assert context["health"]["degradation"]["value"] is None
    assert context["degradation"]["available"] is False
    assert context["degradation"]["value"] is None
    assert context["prediction"]["available"] is True
    assert context["prediction"]["value"] == 120.0
    assert context["prediction"]["unit"] == "engine_hours"


def test_both_unavailable_produces_insufficient_data_without_fabricated_zeroes():
    prediction = generic_prediction(
        "Battery", None, "charge_cycles", status="insufficient_data", available=False
    )
    prediction["reasons"] = ["no_reliable_rul_trend"]

    context = build_health_context(
        component_type="Battery",
        health_result=None,
        prediction_result=prediction,
    )

    assert context["context_status"] == "insufficient_data"
    assert context["health"]["available"] is False
    assert context["health"]["health_score"] is None
    assert context["health"]["health_status"] == "INSUFFICIENT_DATA"
    assert context["health"]["degradation"]["available"] is False
    assert context["health"]["degradation"]["value"] is None
    assert context["prediction"]["available"] is False
    assert context["prediction"]["value"] is None
    assert context["prediction"]["interval"] is None
    assert context["degradation"]["available"] is False
    assert context["degradation"]["value"] is None
    assert context["prediction"]["failure_probability"]["available"] is False


# ---------------------------------------------------------------------------
# Zero RUL versus unavailable, intervals, invalid predictions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "component_type,unit,method",
    [
        ("Tire", "km", "threshold_reached_no_interval_needed"),
        ("Engine Oil", "engine_hours", "service_limit_reached_no_interval_needed"),
        ("Battery", "charge_cycles", "resistance_eol_reached_no_interval_needed"),
    ],
)
def test_valid_zero_rul_and_provided_zero_interval_are_preserved(
    component_type, unit, method
):
    prediction = generic_prediction(
        component_type,
        0.0,
        unit,
        interval={"lower": 0.0, "upper": 0.0, "method": method},
    )

    normalized = normalize_prediction(component_type, prediction)

    assert normalized["available"] is True
    assert normalized["status"] == "available"
    assert normalized["value"] == 0.0
    assert normalized["value"] is not None
    assert normalized["is_zero"] is True
    assert normalized["unit"] == unit
    assert normalized["interval"] == {
        "lower": 0.0,
        "upper": 0.0,
        "method": method,
    }


def test_missing_or_unavailable_prediction_is_not_a_zero():
    missing = normalize_prediction("Tire", None)
    assert missing["available"] is False
    assert missing["value"] is None
    assert missing["is_zero"] is False
    assert "prediction_missing" in missing["reasons"]

    unavailable = normalize_prediction(
        "Tire",
        generic_prediction("Tire", None, "km", status="insufficient_data", available=False),
    )
    assert unavailable["available"] is False
    assert unavailable["value"] is None
    assert unavailable["is_zero"] is False


def test_missing_interval_stays_null_and_is_not_synthesized_from_uncertainty():
    prediction = generic_prediction("Tire", 500.0, "km")
    prediction["uncertainty"] = 25.0
    normalized = normalize_prediction("Tire", prediction)
    assert normalized["available"] is True
    assert normalized["value"] == 500.0
    assert normalized["interval"] is None
    assert normalized["uncertainty"] is None


@pytest.mark.parametrize(
    "bad_interval",
    [
        {"lower": 100.0, "upper": 50.0},
        {"lower": -1.0, "upper": 50.0},
        {"lower": math.nan, "upper": 50.0},
        {"lower": 10.0, "upper": math.inf},
        {"lower": 10.0, "upper": 20.0, "level": 1.5},
        {"lower": 10.0, "upper": 20.0, "valid_samples": -2},
        {"lower": 10.0, "upper": 20.0, "valid_samples": 2.5},
        "not-an-interval",
    ],
)
def test_invalid_interval_is_dropped_with_flag_but_point_prediction_is_retained(
    bad_interval,
):
    normalized = normalize_prediction(
        "Engine Oil",
        generic_prediction("Engine Oil", 80.0, "engine_hours", interval=bad_interval),
    )
    assert normalized["available"] is True
    assert normalized["value"] == 80.0
    assert normalized["interval"] is None
    assert "invalid_prediction_interval" in normalized["reasons"]
    assert "invalid_interval_dropped" in normalized["quality_flags"]


@pytest.mark.parametrize("bad_value", [math.nan, math.inf, -math.inf, -0.01, None, "12"])
def test_invalid_generic_prediction_value_is_unavailable_and_health_preserved(bad_value):
    health = assess_tire_health(tire_records())
    prediction = generic_prediction("Tire", 100.0, "km")
    prediction["prediction_value"] = bad_value

    context = build_health_context(
        component_type="Tire",
        health_result=health,
        prediction_result=prediction,
    )

    assert context["context_status"] == "health_only"
    assert context["health"]["health_score"] == health["health_score"]
    assert context["prediction"]["available"] is False
    assert context["prediction"]["value"] is None
    assert "invalid_prediction_value" in context["prediction"]["reasons"]
    assert "invalid_prediction_value" in context["prediction"]["quality_flags"]


def test_wrong_unit_and_inconsistent_availability_are_rejected_without_conversion():
    wrong_unit = normalize_prediction(
        "Tire", generic_prediction("Tire", 20.0, "days")
    )
    assert wrong_unit["available"] is False
    assert wrong_unit["value"] is None
    assert wrong_unit["unit"] == "km"
    assert "unit_mismatch" in wrong_unit["reasons"]
    assert "invalid_prediction_unit" in wrong_unit["quality_flags"]

    missing_unit = generic_prediction("Battery", 30.0, "charge_cycles")
    missing_unit.pop("unit")
    no_unit = normalize_prediction("Battery", missing_unit)
    assert no_unit["available"] is False
    assert "missing_prediction_unit" in no_unit["reasons"]

    inconsistent = generic_prediction("Engine Oil", 20.0, "engine_hours")
    inconsistent["status"] = "insufficient_data"
    rejected = normalize_prediction("Engine Oil", inconsistent)
    assert rejected["available"] is False
    assert rejected["value"] is None
    assert "inconsistent_prediction_availability" in rejected["reasons"]
    assert "inconsistent_prediction_availability" in rejected["quality_flags"]

    bad_flag = generic_prediction("Engine Oil", 20.0, "engine_hours")
    bad_flag["prediction_available"] = "yes"
    rejected_flag = normalize_prediction("Engine Oil", bad_flag)
    assert rejected_flag["available"] is False
    assert "invalid_prediction_availability" in rejected_flag["reasons"]


def test_false_availability_with_non_null_value_is_rejected():
    prediction = generic_prediction("Tire", 500.0, "km")
    prediction["prediction_available"] = False
    normalized = normalize_prediction("Tire", prediction)
    assert normalized["available"] is False
    assert normalized["value"] is None
    assert "inconsistent_prediction_availability" in normalized["reasons"]
    assert "inconsistent_prediction_availability" in normalized["quality_flags"]


# ---------------------------------------------------------------------------
# Brake Pad API/persisted shapes and failure probability
# ---------------------------------------------------------------------------


def test_brake_api_lstm_shape_preserves_interval_uncertainty_and_infers_legacy_days():
    raw = {
        "prediction_id": 7,
        "predicted_rul_days": 120.5,
        "uncertainty_days": 12.3,
        "lower_bound_days": 96.4,
        "upper_bound_days": 144.6,
        "mc_samples": 50,
        "model": "LSTM",
        "uncertainty_method": "Monte Carlo Dropout",
    }
    normalized = normalize_prediction("Brake Pad", raw)

    assert normalized["available"] is True
    assert normalized["value"] == 120.5
    assert normalized["unit"] == "days"
    assert normalized["unit_inferred"] is True
    assert normalized["unit_source"] == "legacy_field:predicted_rul_days"
    assert normalized["uncertainty"] == {
        "value": 12.3,
        "unit": "days",
        "metric": "standard_deviation",
    }
    assert normalized["interval"] == {"lower": 96.4, "upper": 144.6}
    assert normalized["model"] == {
        "name": "LSTM",
        "uncertainty_method": "Monte Carlo Dropout",
    }
    assert normalized["uncertainty_method"] == "Monte Carlo Dropout"
    assert normalized["source_metadata"]["mc_samples"] == 50
    assert normalized["source_metadata"]["prediction_id"] == 7


def test_brake_predict_rul_uncertainty_shape_preserves_ensemble_metadata():
    raw = {
        "predicted_rul_days": 88.0,
        "uncertainty_days": 9.5,
        "rul_lower_bound": 78.5,
        "rul_upper_bound": 97.5,
        "individual_predictions": [84.0, 90.0, 90.0],
        "uncertainty_id": 3,
    }
    normalized = normalize_prediction("Brake Pad", raw)
    assert normalized["available"] is True
    assert normalized["value"] == 88.0
    assert normalized["interval"] == {"lower": 78.5, "upper": 97.5}
    assert normalized["uncertainty"]["value"] == 9.5
    assert normalized["source_metadata"]["individual_predictions"] == [84.0, 90.0, 90.0]
    assert normalized["source_metadata"]["uncertainty_id"] == 3


def test_brake_persisted_record_shape_preserves_ambiguous_provenance_exactly():
    raw = {
        "id": 11,
        "predicted_rul": 60.0,
        "uncertainty": 5.0,
        "lower_bound": 50.0,
        "upper_bound": 70.0,
        "prediction_timestamp": "2026-01-01T00:00:00",
        "model_name": "LSTM",
        "uncertainty_method": "Monte Carlo Dropout",
    }
    normalized = normalize_prediction("Brake Pad", raw)
    assert normalized["available"] is True
    assert normalized["value"] == 60.0
    assert normalized["unit"] == "days"
    assert normalized["unit_inferred"] is True
    assert normalized["unit_source"] == "legacy_field:predicted_rul"
    assert normalized["interval"] == {"lower": 50.0, "upper": 70.0}
    assert normalized["uncertainty"] == {
        "value": 5.0,
        "unit": "days",
        "metric": "standard_deviation",
    }
    assert normalized["model"]["model_name"] == "LSTM"
    assert normalized["model"]["uncertainty_method"] == "Monte Carlo Dropout"
    assert normalized["uncertainty_method"] == "Monte Carlo Dropout"
    assert normalized["source_metadata"]["id"] == 11
    assert normalized["source_metadata"]["prediction_timestamp"] == "2026-01-01T00:00:00"


def test_brake_valid_zero_rul_is_distinct_from_missing():
    zero = normalize_prediction(
        "Brake Pad",
        {
            "predicted_rul_days": 0.0,
            "lower_bound_days": 0.0,
            "upper_bound_days": 0.0,
        },
    )
    assert zero["available"] is True
    assert zero["value"] == 0.0
    assert zero["is_zero"] is True
    assert zero["interval"] == {"lower": 0.0, "upper": 0.0}

    missing = normalize_prediction("Brake Pad", {})
    assert missing["available"] is False
    assert missing["value"] is None
    assert missing["is_zero"] is False
    assert "prediction_missing" in missing["reasons"]


def test_brake_explicit_wrong_unit_and_inconsistent_fields_are_rejected():
    wrong = normalize_prediction(
        "Brake Pad", {"predicted_rul_days": 20.0, "unit": "km"}
    )
    assert wrong["available"] is False
    assert "unit_mismatch" in wrong["reasons"]

    bad_value = normalize_prediction(
        "Brake Pad", {"predicted_rul_days": math.nan}
    )
    assert bad_value["available"] is False
    assert "invalid_prediction_value" in bad_value["reasons"]

    negative = normalize_prediction("Brake Pad", {"predicted_rul_days": -1.0})
    assert negative["available"] is False
    assert "invalid_prediction_value" in negative["reasons"]

    inconsistent = normalize_prediction(
        "Brake Pad", {"predicted_rul_days": 20.0, "predicted_rul": 21.0}
    )
    assert inconsistent["available"] is False
    assert "inconsistent_rul_values" in inconsistent["reasons"]
    assert "inconsistent_rul_values" in inconsistent["quality_flags"]

    error_payload = normalize_prediction("Brake Pad", {"error": "No sensor data found"})
    assert error_payload["available"] is False
    assert "prediction_error" in error_payload["reasons"]
    assert error_payload["details"]["source_error"] == "No sensor data found"


def test_brake_invalid_or_incomplete_interval_drops_interval_only():
    incomplete = normalize_prediction(
        "Brake Pad", {"predicted_rul_days": 30.0, "lower_bound_days": 20.0}
    )
    assert incomplete["available"] is True
    assert incomplete["value"] == 30.0
    assert incomplete["interval"] is None
    assert "incomplete_prediction_interval" in incomplete["reasons"]
    assert "prediction_interval_incomplete" in incomplete["quality_flags"]

    invalid = normalize_prediction(
        "Brake Pad",
        {"predicted_rul_days": 30.0, "predicted_rul": 30.0, "uncertainty_days": 4.0}
        | {"lower_bound_days": 40.0, "upper_bound_days": 20.0},
    )
    assert invalid["available"] is True
    assert invalid["value"] == 30.0
    assert invalid["interval"] is None
    assert "invalid_prediction_interval" in invalid["reasons"]
    assert "invalid_interval_dropped" in invalid["quality_flags"]
    assert invalid["uncertainty"]["value"] == 4.0


def test_brake_invalid_uncertainty_is_dropped_without_affecting_prediction():
    normalized = normalize_prediction(
        "Brake Pad",
        {
            "predicted_rul_days": 50.0,
            "uncertainty_days": math.nan,
        },
    )
    assert normalized["available"] is True
    assert normalized["value"] == 50.0
    assert normalized["uncertainty"] is None
    assert "invalid_prediction_uncertainty" in normalized["reasons"]
    assert "invalid_uncertainty_dropped" in normalized["quality_flags"]


def test_brake_failure_probability_preserves_30_day_horizon_and_risk_only_when_valid():
    raw = {
        "failure_probability": 0.95,
        "risk_level": "CRITICAL",
    }
    normalized = normalize_failure_probability("Brake Pad", raw)
    assert normalized["available"] is True
    assert normalized["value"] == 0.95
    assert normalized["risk_level"] == "CRITICAL"
    assert normalized["horizon"] == BRAKE_FAILURE_HORIZON_DAYS == 30.0
    assert normalized["horizon_unit"] == "days"
    assert normalized["reason"] is None

    missing = normalize_failure_probability("Brake Pad", None)
    assert missing["available"] is False
    assert missing["value"] is None
    assert missing["horizon"] is None
    assert missing["reason"] == "failure_probability_missing"

    for payload, reason in (
        ({"failure_probability": 1.2, "risk_level": "LOW"}, "invalid_failure_probability"),
        ({"failure_probability": math.nan, "risk_level": "LOW"}, "invalid_failure_probability"),
        ({"failure_probability": 0.2, "risk_level": "UNKNOWN"}, "invalid_failure_risk_level"),
        ({"failure_probability": 0.2}, "invalid_failure_risk_level"),
        ("invalid", "invalid_failure_probability_payload"),
    ):
        result = normalize_failure_probability("Brake Pad", payload)
        assert result["available"] is False
        assert result["value"] is None
        assert result["risk_level"] is None
        assert result["horizon"] is None
        assert result["reason"] == reason


def test_brake_failure_probability_is_integrated_without_recalculation():
    prediction = {
        "predicted_rul_days": 12.0,
        "uncertainty_days": 3.0,
        "lower_bound_days": 6.0,
        "upper_bound_days": 18.0,
    }
    failure = {"failure_probability": 0.99, "risk_level": "CRITICAL"}
    context = build_health_context(
        component_type="Brake Pad",
        health_result={"health_status": "CRITICAL", "confidence": "HIGH"},
        prediction_result=prediction,
        failure_probability=failure,
    )
    fp = context["prediction"]["failure_probability"]
    assert fp["available"] is True
    assert fp["value"] == 0.99
    assert fp["risk_level"] == "CRITICAL"
    assert fp["horizon"] == 30.0
    assert context["context_status"] == "complete"

    missing = build_health_context(
        component_type="Brake Pad",
        health_result={"health_status": "HEALTHY", "confidence": "HIGH"},
        prediction_result=prediction,
        failure_probability=None,
    )
    missing_fp = missing["prediction"]["failure_probability"]
    assert missing_fp["available"] is False
    assert missing_fp["value"] is None
    assert missing_fp["horizon"] is None
    assert missing_fp["reason"] == "failure_probability_missing"


def test_non_brake_failure_probability_is_always_unavailable_even_if_payload_looks_valid():
    for component_type, unit, value in (
        ("Tire", "km", 500.0),
        ("Engine Oil", "engine_hours", 20.0),
        ("Battery", "charge_cycles", 40.0),
    ):
        health = {
            "status": "ok",
            "health_score": 80.0,
            "health_status": "HEALTHY",
            "confidence": "HIGH",
            "degradation": degradation_state(available=False, reason="test_reason"),
        }
        context = build_health_context(
            component_type=component_type,
            health_result=health,
            prediction_result=generic_prediction(component_type, value, unit),
            failure_probability={
                "failure_probability": 0.9,
                "risk_level": "CRITICAL",
                "horizon": 30,
            },
        )
        fp = context["prediction"]["failure_probability"]
        assert fp["available"] is False
        assert fp["value"] is None
        assert fp["risk_level"] is None
        assert fp["horizon"] is None
        assert fp["horizon_unit"] is None
        assert fp["reason"] == "component_failure_horizon_not_defined"


# ---------------------------------------------------------------------------
# Degradation independence, Brake metadata preservation, immutability/JSON
# ---------------------------------------------------------------------------


def test_unavailable_degradation_is_preserved_and_never_derived_from_rul():
    health = assess_tire_health(tire_records())
    health["degradation"] = degradation_state(
        available=False, reason="insufficient_wear_signal"
    )
    context = build_health_context(
        component_type="Tire",
        health_result=health,
        prediction_result=generic_prediction("Tire", 900.0, "km"),
    )
    assert context["prediction"]["value"] == 900.0
    assert context["degradation"]["available"] is False
    assert context["degradation"]["value"] is None
    assert context["degradation"]["reason"] == "insufficient_wear_signal"
    assert context["health"]["degradation"] == health["degradation"]


def test_brake_health_metadata_shap_urgency_gaps_conflicts_and_twin_are_preserved():
    created_at = datetime(2026, 2, 1, 12, 30, 0)
    health_result = {
        "health_status": "WARNING",
        "urgency": "Schedule replacement soon.",
        "confidence": "HIGH",
        "predicted_rul_days": 18.0,
        "uncertainty_days": 4.0,
        "rul_interval": {"lower": 10.0, "upper": 26.0},
        "failure_probability": 0.72,
        "risk_level": "HIGH",
        "survival_score_30d": 35.0,
        "digital_twin": {
            "health_score": 55.0,
            "status": "WARNING",
            "degradation_rate": 0.08,
        },
        "shap": {
            "available": True,
            "most_influential_feature": "thickness",
            "contributions": {"thickness": 0.4},
            "note": "SHAP source note",
        },
        "summary": "source summary",
        "data_gaps": ["thickness missing in one reading"],
        "conflicts": ["twin_probability_mismatch:example"],
        "assessment_id": 5,
        "created_at": created_at,
    }
    prediction = {
        "prediction_id": 9,
        "predicted_rul_days": 18.0,
        "uncertainty_days": 4.0,
        "lower_bound_days": 10.0,
        "upper_bound_days": 26.0,
        "mc_samples": 50,
        "model": "LSTM",
        "uncertainty_method": "Monte Carlo Dropout",
    }
    context = build_health_context(
        component_type="Brake Pad",
        health_result=health_result,
        prediction_result=prediction,
        failure_probability={
            "failure_probability": 0.72,
            "risk_level": "HIGH",
        },
    )

    preserved = context["health"]
    assert preserved["available"] is True
    assert preserved["urgency"] == "Schedule replacement soon."
    assert preserved["shap"] == health_result["shap"]
    assert preserved["digital_twin"] == health_result["digital_twin"]
    assert preserved["data_gaps"] == ["thickness missing in one reading"]
    assert preserved["conflicts"] == ["twin_probability_mismatch:example"]
    assert preserved["summary"] == "source summary"
    assert preserved["assessment_id"] == 5
    assert preserved["created_at"] == "2026-02-01T12:30:00"
    assert context["prediction"]["failure_probability"]["value"] == 0.72
    assert context["prediction"]["failure_probability"]["risk_level"] == "HIGH"
    assert context["prediction"]["model"] == {
        "name": "LSTM",
        "uncertainty_method": "Monte Carlo Dropout",
    }
    assert context["context_status"] == "complete"
    assert "thickness missing in one reading" in context["data_gaps"]
    assert "twin_probability_mismatch:example" in context["conflicts"]


def test_inputs_are_not_mutated_and_output_is_json_safe_with_numpy_scalars():
    health_result = assess_tire_health(tire_records())
    prediction = generic_prediction(
        "Tire",
        np.float64(500.0),
        "km",
        interval={
            "lower": np.float64(450.0),
            "upper": np.float64(550.0),
            "level": np.float64(0.95),
            "valid_samples": np.int64(200),
        },
    )
    prediction["details"] = {
        "nested": {
            "scalar": np.int64(4),
            "float": np.float64(1.25),
            "items": (np.int64(1), np.int64(2)),
            "nonfinite": np.float64(math.nan),
        },
        "timestamp": datetime(2026, 1, 1, tzinfo=timezone.utc),
    }
    metadata = {
        "source": np.str_("test"),
        "flags": {"a", "b"},
        "number": np.float64(2.5),
    }

    health_before = copy.deepcopy(health_result)
    prediction_before = copy.deepcopy(prediction)
    metadata_before = copy.deepcopy(metadata)

    context = build_health_context(
        component_type="Tire",
        health_result=health_result,
        prediction_result=prediction,
        context_metadata=metadata,
    )

    assert health_result == health_before
    assert prediction == prediction_before
    assert metadata == metadata_before
    assert list(context["prediction"]["details"]["nested"]["items"]) == [1, 2]
    assert context["prediction"]["details"]["timestamp"] == "2026-01-01T00:00:00+00:00"
    assert context["context_metadata"]["number"] == 2.5
    assert context["context_metadata"]["flags"] in (["a", "b"], ["b", "a"])

    serialized = json.dumps(context, allow_nan=False)
    assert isinstance(serialized, str)
    round_tripped = json.loads(serialized)
    assert round_tripped["prediction"]["value"] == 500.0
    assert round_tripped["prediction"]["unit"] == "km"


def test_numpy_scalar_prediction_health_score_and_status_are_handled_safely():
    health = assess_oil_health(oil_records())
    health["health_score"] = np.float64(health["health_score"])
    prediction = generic_prediction(
        "Engine Oil", np.float64(42.0), "engine_hours",
        interval={"lower": np.float64(40.0), "upper": np.float64(44.0)},
    )
    context = build_health_context(
        component_type="Engine Oil",
        health_result=health,
        prediction_result=prediction,
    )
    assert context["context_status"] == "complete"
    assert context["prediction"]["value"] == 42.0
    assert context["health"]["health_score"] == health["health_score"]
    json.dumps(context, allow_nan=False)


def test_unsupported_component_rejected_by_all_public_entrypoints():
    with pytest.raises(ValueError):
        normalize_prediction("Unknown", {})
    with pytest.raises(ValueError):
        normalize_failure_probability("Unknown", None)
    with pytest.raises(ValueError):
        build_health_context(component_type="Unknown")
