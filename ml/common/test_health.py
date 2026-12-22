import math

import pytest

from ml.common.health import (
    HealthStatusThresholds,
    build_health_result,
    degradation_state,
    health_confidence,
    unavailable_health_result,
)


def test_status_thresholds_are_configurable_and_validated():
    thresholds = HealthStatusThresholds()
    assert thresholds.classify(100.0) == "HEALTHY"
    assert thresholds.classify(70.0) == "HEALTHY"
    assert thresholds.classify(69.99) == "GOOD"
    assert thresholds.classify(40.0) == "GOOD"
    assert thresholds.classify(39.99) == "WARNING"
    assert thresholds.classify(20.0) == "WARNING"
    assert thresholds.classify(19.99) == "CRITICAL"
    assert thresholds.classify(0.0) == "CRITICAL"

    custom = thresholds.with_overrides(healthy_min=90.0, good_min=60.0, warning_min=30.0)
    assert custom.classify(85.0) == "GOOD"
    assert custom.classify(35.0) == "WARNING"

    with pytest.raises(ValueError):
        HealthStatusThresholds(healthy_min=30.0, good_min=40.0, warning_min=20.0)
    with pytest.raises(ValueError):
        thresholds.classify(math.nan)
    with pytest.raises(ValueError):
        thresholds.classify(101.0)


def test_degradation_state_keeps_unavailable_value_none_and_requires_reason():
    available = degradation_state(
        available=True,
        value=1.25,
        metric="metric_x",
        unit="unit/hour",
        basis="robust_trend",
    )
    assert available["available"] is True
    assert available["value"] == 1.25
    assert available["unit"] == "unit/hour"

    missing = degradation_state(available=False, reason="insufficient_trend")
    assert missing["available"] is False
    assert missing["value"] is None
    assert missing["reason"] == "insufficient_trend"

    with pytest.raises(ValueError):
        degradation_state(available=False)
    with pytest.raises(ValueError):
        degradation_state(available=True, value=0.0, metric="m", unit="u")
    with pytest.raises(ValueError):
        degradation_state(
            available=True, value=math.inf, metric="m", unit="u", basis="b"
        )


def test_build_health_result_prevents_fabricated_zero_for_unavailable():
    unavailable = unavailable_health_result(
        component_type="Demo",
        reasons=["insufficient_readings"],
        quality_flags=["insufficient_readings"],
        data_sufficiency={"accepted_count": 0},
        explanation={"summary": "missing"},
    )
    assert unavailable["status"] == "insufficient_data"
    assert unavailable["health_score"] is None
    assert unavailable["health_status"] == "INSUFFICIENT_DATA"
    assert unavailable["confidence"] is None
    assert unavailable["degradation"]["available"] is False
    assert unavailable["degradation"]["value"] is None

    with pytest.raises(ValueError):
        build_health_result(
            component_type="Demo",
            status="insufficient_data",
            health_score=0.0,
            health_status="INSUFFICIENT_DATA",
            confidence=None,
            data_sufficiency={},
            degradation=degradation_state(available=False, reason="missing"),
            explanation={},
        )
    with pytest.raises(ValueError):
        build_health_result(
            component_type="Demo",
            status="ok",
            health_score=None,
            health_status="HEALTHY",
            confidence="HIGH",
            data_sufficiency={},
            degradation=degradation_state(available=False, reason="missing"),
            explanation={},
        )


def test_health_confidence_policy():
    assert health_confidence(degradation_available=True, rejected_count=0) == "HIGH"
    assert health_confidence(degradation_available=True, rejected_count=2) == "MEDIUM"
    assert health_confidence(degradation_available=False, rejected_count=0) == "LOW"
