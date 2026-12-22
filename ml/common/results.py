"""Shared JSON-safe prediction result envelope."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np


def to_jsonable(value: Any) -> Any:
    """Convert numpy/scalar containers into JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    return value


def build_envelope(
    *,
    component_type: str,
    status: str,
    prediction_value: Optional[float],
    unit: Optional[str],
    interval: Optional[dict],
    data_sufficiency: dict,
    quality_flags: list[str],
    reasons: list[str],
    model: dict,
    explanation: dict,
    abnormal_flags: Optional[list[dict]] = None,
    details: Optional[dict] = None,
    assumptions: Optional[list[str]] = None,
    data_provenance: str = "persisted_vehicle_telemetry",
) -> dict:
    available = status == "ok" and prediction_value is not None
    return to_jsonable(
        {
            "component_type": component_type,
            "status": status if available or status == "insufficient_data" else status,
            "prediction_available": bool(available),
            "prediction_value": prediction_value if available else None,
            "unit": unit if available else unit,
            "interval": interval if available else None,
            "data_sufficiency": data_sufficiency,
            "quality_flags": list(quality_flags),
            "reasons": list(reasons),
            "model": model,
            "explanation": explanation,
            "abnormal_flags": list(abnormal_flags or []),
            "details": details or {},
            "assumptions": list(assumptions or []),
            "data_provenance": data_provenance,
            "uses_generated_training_data": False,
            "synthetic_data_caveat": (
                "Prototype assumptions are synthetic/statistical, not real-world "
                "validated engineering limits. Synthetic CSV datasets are for "
                "testing/validation/demo only and are never mixed into API telemetry."
            ),
        }
    )


def insufficient_envelope(
    *,
    component_type: str,
    unit: Optional[str],
    data_sufficiency: dict,
    quality_flags: list[str],
    reasons: list[str],
    model: dict,
    explanation: dict,
    abnormal_flags: Optional[list[dict]] = None,
    details: Optional[dict] = None,
    assumptions: Optional[list[str]] = None,
) -> dict:
    return build_envelope(
        component_type=component_type,
        status="insufficient_data",
        prediction_value=None,
        unit=unit,
        interval=None,
        data_sufficiency=data_sufficiency,
        quality_flags=quality_flags,
        reasons=reasons,
        model=model,
        explanation=explanation,
        abnormal_flags=abnormal_flags,
        details=details,
        assumptions=assumptions,
    )
