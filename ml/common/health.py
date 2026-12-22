"""Lightweight shared contracts for component health strategies.

Component-specific physical formulas stay in each component package. This
module only defines the common result shape, configurable score-to-status
thresholds, and helpers that enforce honest unavailable/insufficient-data
representation (missing values are never replaced with fabricated zeroes).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Any, Optional

from ml.common.results import to_jsonable

HEALTH_STATUSES = ("HEALTHY", "GOOD", "WARNING", "CRITICAL")
UNAVAILABLE_HEALTH_STATUS = "INSUFFICIENT_DATA"
VALID_CONFIDENCE = ("HIGH", "MEDIUM", "LOW")
VALID_AVAILABILITY = ("ok", "insufficient_data")
DEFAULT_DATA_PROVENANCE = "persisted_vehicle_telemetry"


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


@dataclass(frozen=True)
class HealthStatusThresholds:
    """Configurable prototype score bands (0-100 scale)."""

    healthy_min: float = 70.0
    good_min: float = 40.0
    warning_min: float = 20.0

    def __post_init__(self) -> None:
        for name in ("healthy_min", "good_min", "warning_min"):
            value = getattr(self, name)
            if not _is_finite_number(value):
                raise ValueError(f"{name} must be a finite number")
        if not (0.0 <= self.warning_min < self.good_min < self.healthy_min <= 100.0):
            raise ValueError(
                "status thresholds must satisfy 0 <= warning_min < good_min < healthy_min <= 100"
            )

    def classify(self, health_score: float) -> str:
        if not _is_finite_number(health_score):
            raise ValueError("health_score must be a finite number")
        score = float(health_score)
        if not (0.0 <= score <= 100.0):
            raise ValueError("health_score must be within 0..100")
        if score >= self.healthy_min:
            return "HEALTHY"
        if score >= self.good_min:
            return "GOOD"
        if score >= self.warning_min:
            return "WARNING"
        return "CRITICAL"

    def with_overrides(self, **overrides: object) -> "HealthStatusThresholds":
        return replace(self, **overrides)


def degradation_state(
    *,
    available: bool,
    value: Optional[float] = None,
    metric: Optional[str] = None,
    unit: Optional[str] = None,
    basis: Optional[str] = None,
    reason: Optional[str] = None,
    details: Optional[dict] = None,
) -> dict:
    """Build a JSON-safe degradation block.

    If `available` is false the value is always None and a reason is required;
    callers must not persist a fabricated 0.0 for an unknown trend.
    """
    if available:
        if not _is_finite_number(value):
            raise ValueError("available degradation requires a finite value")
        for field_name, field_value in (("metric", metric), ("unit", unit), ("basis", basis)):
            if not isinstance(field_value, str) or not field_value.strip():
                raise ValueError(f"available degradation requires non-empty {field_name}")
        return to_jsonable(
            {
                "available": True,
                "value": float(value),
                "metric": metric,
                "unit": unit,
                "basis": basis,
                "reason": None,
                "details": details or {},
            }
        )

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("unavailable degradation requires a reason")
    return to_jsonable(
        {
            "available": False,
            "value": None,
            "metric": metric,
            "unit": unit,
            "basis": basis,
            "reason": reason,
            "details": details or {},
        }
    )


def build_health_result(
    *,
    component_type: str,
    status: str,
    health_score: Optional[float],
    health_status: Optional[str],
    confidence: Optional[str],
    data_sufficiency: dict,
    degradation: dict,
    health_indicators: Optional[list[dict]] = None,
    abnormal_flags: Optional[list[dict]] = None,
    explanation: dict,
    assumptions: Optional[list[str]] = None,
    quality_flags: Optional[list[str]] = None,
    reasons: Optional[list[str]] = None,
    strategy: Optional[dict] = None,
    details: Optional[dict] = None,
    data_provenance: str = DEFAULT_DATA_PROVENANCE,
) -> dict:
    """Build a consistent health strategy result envelope."""
    if status not in VALID_AVAILABILITY:
        raise ValueError(f"status must be one of {VALID_AVAILABILITY}")

    if status == "ok":
        if not _is_finite_number(health_score):
            raise ValueError("ok health result requires a finite health_score")
        score = float(health_score)
        if not (0.0 <= score <= 100.0):
            raise ValueError("health_score must be within 0..100")
        if health_status not in HEALTH_STATUSES:
            raise ValueError(f"ok health result requires health_status in {HEALTH_STATUSES}")
        if confidence not in VALID_CONFIDENCE:
            raise ValueError(f"ok health result requires confidence in {VALID_CONFIDENCE}")
    else:
        if health_score is not None:
            raise ValueError("insufficient_data health result must not include a health_score")
        if health_status != UNAVAILABLE_HEALTH_STATUS:
            raise ValueError(
                "insufficient_data health result requires "
                f"health_status={UNAVAILABLE_HEALTH_STATUS}"
            )
        if confidence is not None and confidence not in VALID_CONFIDENCE:
            raise ValueError(f"confidence must be in {VALID_CONFIDENCE} or None")
        score = None

    if not isinstance(data_provenance, str) or not data_provenance.strip():
        raise ValueError("data_provenance must be a non-empty string")

    return to_jsonable(
        {
            "component_type": component_type,
            "status": status,
            "health_score": score,
            "health_status": health_status,
            "confidence": confidence,
            "data_sufficiency": data_sufficiency,
            "degradation": degradation,
            "health_indicators": list(health_indicators or []),
            "abnormal_flags": list(abnormal_flags or []),
            "explanation": explanation,
            "assumptions": list(assumptions or []),
            "quality_flags": list(quality_flags or []),
            "reasons": list(reasons or []),
            "strategy": strategy or {},
            "details": details or {},
            "data_provenance": data_provenance,
            "uses_generated_training_data": False,
        }
    )


def unavailable_health_result(
    *,
    component_type: str,
    reasons: list[str],
    quality_flags: list[str],
    data_sufficiency: dict,
    explanation: dict,
    assumptions: Optional[list[str]] = None,
    abnormal_flags: Optional[list[dict]] = None,
    health_indicators: Optional[list[dict]] = None,
    strategy: Optional[dict] = None,
    details: Optional[dict] = None,
    degradation: Optional[dict] = None,
) -> dict:
    """Build an honest insufficient-data result with no fabricated health score."""
    return build_health_result(
        component_type=component_type,
        status="insufficient_data",
        health_score=None,
        health_status=UNAVAILABLE_HEALTH_STATUS,
        confidence=None,
        data_sufficiency=data_sufficiency,
        degradation=degradation
        or degradation_state(available=False, reason="insufficient_data"),
        health_indicators=health_indicators,
        abnormal_flags=abnormal_flags,
        explanation=explanation,
        assumptions=assumptions,
        quality_flags=quality_flags,
        reasons=reasons,
        strategy=strategy,
        details=details,
    )


def health_confidence(
    *,
    degradation_available: bool,
    rejected_count: int = 0,
) -> str:
    """Simple transparent confidence policy shared by Stage 1 strategies."""
    if not degradation_available:
        return "LOW"
    if rejected_count > 0:
        return "MEDIUM"
    return "HIGH"


__all__ = [
    "DEFAULT_DATA_PROVENANCE",
    "HEALTH_STATUSES",
    "HealthStatusThresholds",
    "UNAVAILABLE_HEALTH_STATUS",
    "VALID_AVAILABILITY",
    "VALID_CONFIDENCE",
    "build_health_result",
    "degradation_state",
    "health_confidence",
    "unavailable_health_result",
]
