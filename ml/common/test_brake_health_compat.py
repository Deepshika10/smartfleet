"""Brake Pad backward-compatibility and registry reference checks for Stage 1."""

import importlib
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.components.registry import get_spec
from app.services.digital_twin_service import (
    calculate_degradation_rate,
    calculate_health_score,
    determine_status,
)
from ml.health.health_rules import classify_health


def test_brake_digital_twin_formulas_and_thresholds_unchanged():
    assert calculate_health_score(10.0, 60.0, 5.0) == 100.0
    assert calculate_health_score(3.0, 110.0, 30.0) == 20.0
    assert calculate_health_score(5.0, 85.0, 15.0) == 51.14

    assert calculate_degradation_rate(9.0, 8.0, 1000.0) == 0.001
    assert calculate_degradation_rate(8.0, 9.0, 1000.0) == 0.0
    assert calculate_degradation_rate(9.0, 8.0, 0.0) == 0.0

    assert determine_status(70.0) == "HEALTHY"
    assert determine_status(69.99) == "WARNING"
    assert determine_status(40.0) == "WARNING"
    assert determine_status(39.99) == "CRITICAL"


def test_brake_health_classification_outputs_unchanged():
    healthy = classify_health(
        90.0,
        0.10,
        80.0,
        digital_twin_status="HEALTHY",
        thickness=8.0,
        temperature=60.0,
        uncertainty=5.0,
        upper_bound=100.0,
    )
    assert healthy["health_status"] == "HEALTHY"
    assert healthy["confidence"] == "HIGH"
    assert healthy["urgency"] == "Continue routine monitoring."
    assert healthy["conflicts"] == []
    assert healthy["data_gaps"] == []
    assert healthy["survival_score_30d"] == 90.0

    warning = classify_health(
        45.0,
        0.50,
        35.0,
        digital_twin_status="HEALTHY",
        thickness=7.0,
        temperature=70.0,
        uncertainty=5.0,
        upper_bound=55.0,
    )
    assert warning["health_status"] == "WARNING"
    assert warning["confidence"] == "HIGH"

    critical = classify_health(
        80.0,
        0.95,
        70.0,
        digital_twin_status="HEALTHY",
        thickness=8.0,
        temperature=60.0,
        uncertainty=5.0,
        upper_bound=90.0,
    )
    assert critical["health_status"] == "CRITICAL"
    assert "twin_probability_mismatch:healthy_twin_critical_risk" in critical["conflicts"]

    escalated = classify_health(
        90.0,
        0.10,
        80.0,
        digital_twin_status="HEALTHY",
        thickness=3.0,
        temperature=60.0,
        uncertainty=5.0,
        upper_bound=100.0,
    )
    assert escalated["health_status"] == "GOOD"
    assert escalated["sensor_escalation"] == "thickness_mm=3.0<=3.5"


def test_registry_refs_point_to_actual_implemented_callables():
    expected = {
        "Brake Pad": (
            "ml.prediction.lstm_rul_predictor:predict_rul",
            "ml.health.health_rules:classify_health",
        ),
        "Tire": (
            "ml.tire.tire_prediction:predict_tire_rul",
            "ml.tire.tire_health:assess_tire_health",
        ),
        "Engine Oil": (
            "ml.oil.oil_prediction:predict_engine_oil",
            "ml.oil.oil_health:assess_oil_health",
        ),
        "Battery": (
            "ml.battery.battery_prediction:predict_battery",
            "ml.battery.battery_health:assess_battery_health",
        ),
    }
    for component_type, (model_ref, health_ref) in expected.items():
        spec = get_spec(component_type)
        assert spec.model_ref == model_ref
        assert spec.health_ref == health_ref
        for ref in (model_ref, health_ref):
            assert "(planned)" not in ref
            module_name, attr_name = ref.split(":", 1)
            module = importlib.import_module(module_name)
            assert callable(getattr(module, attr_name))
