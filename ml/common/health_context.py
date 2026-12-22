"""Pure prediction-to-health context adapter for all four components.

This module does not run models, read the database, recalculate health, or
change prediction outputs. It only normalizes existing health and prediction
results into a consistent, JSON-safe context while preserving native RUL units,
uncertainty/provenance fields, and the distinction between unavailable and
valid zero values.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timezone
import math
import numbers
from typing import Any, Optional

import numpy as np

from ml.common.health import HEALTH_STATUSES, UNAVAILABLE_HEALTH_STATUS, degradation_state
from ml.common.results import to_jsonable

CANONICAL_RUL_UNITS = {
    "Brake Pad": "days",
    "Tire": "km",
    "Engine Oil": "engine_hours",
    "Battery": "charge_cycles",
}

BRAKE_FAILURE_HORIZON_DAYS = 30.0
BRAKE_RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
NON_BRAKE_FAILURE_REASON = "component_failure_horizon_not_defined"

_INTEGRATION_NOTE = (
    "Prediction availability does not modify component health score/status."
)

_GENERIC_CONSUMED_FIELDS = {
    "component_type",
    "vehicle_id",
    "component_id",
    "status",
    "prediction_available",
    "prediction_value",
    "unit",
    "interval",
    "data_sufficiency",
    "quality_flags",
    "reasons",
    "model",
    "explanation",
    "abnormal_flags",
    "details",
    "assumptions",
    "data_provenance",
    "uses_generated_training_data",
    "synthetic_data_caveat",
    "failure_probability",
    "risk_level",
}

_BRAKE_CONSUMED_FIELDS = {
    "component_type",
    "vehicle_id",
    "component_id",
    "predicted_rul_days",
    "predicted_rul",
    "uncertainty_days",
    "uncertainty",
    "lower_bound_days",
    "upper_bound_days",
    "rul_lower_bound",
    "rul_upper_bound",
    "rul_interval",
    "lower_bound",
    "upper_bound",
    "unit",
    "rul_unit",
    "model",
    "model_name",
    "uncertainty_method",
    "data_sufficiency",
    "quality_flags",
    "reasons",
    "explanation",
    "abnormal_flags",
    "details",
    "assumptions",
    "data_provenance",
    "failure_probability",
    "risk_level",
    "error",
}


def canonical_rul_unit(component_type: str) -> str:
    """Return the native RUL unit for a supported component type."""
    if not isinstance(component_type, str) or not component_type.strip():
        raise ValueError("component_type must be a non-empty string")
    key = component_type.strip()
    if key not in CANONICAL_RUL_UNITS:
        raise ValueError(
            f"Unsupported component type: {component_type!r}. "
            f"Supported types: {sorted(CANONICAL_RUL_UNITS)}"
        )
    return CANONICAL_RUL_UNITS[key]


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return False
    if not isinstance(value, numbers.Real):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _json_safe(value: Any) -> Any:
    """Copy an arbitrary value into deterministic JSON-safe Python objects."""
    if isinstance(value, Mapping):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted((_json_safe(v) for v in value), key=lambda item: repr(item))
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (datetime, date)):
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.astimezone(timezone.utc).isoformat()
        return value.isoformat()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (np.floating, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    if isinstance(value, bool) or value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    return str(value)


def _as_mapping(value: Any) -> Optional[Mapping]:
    if isinstance(value, Mapping):
        return value
    return None


def _list_copy(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return _json_safe(list(value))
    return [_json_safe(value)]


def _dict_copy(value: Any) -> dict:
    if value is None:
        return {}
    if isinstance(value, Mapping):
        safe = _json_safe(value)
        return safe if isinstance(safe, dict) else {}
    return {}


def _append_unique(items: list, value: Any) -> None:
    if value is not None and value not in items:
        items.append(_json_safe(value))


def _append_list_unique(items: list, values: Any) -> None:
    for value in _list_copy(values):
        _append_unique(items, value)


def _safe_alias_value(raw: Mapping, names: tuple[str, ...]) -> tuple[Optional[str], Any]:
    for name in names:
        if name in raw and raw.get(name) is not None:
            return name, raw.get(name)
    return None, None


def _model_metadata(raw: Mapping) -> dict:
    model_value = raw.get("model")
    if isinstance(model_value, Mapping):
        model = _dict_copy(model_value)
    elif isinstance(model_value, str) and model_value.strip():
        model = {"name": model_value}
    else:
        model = {}
    model_name = raw.get("model_name")
    if "name" not in model and isinstance(model_name, str) and model_name.strip():
        model["name"] = model_name
    if model_name is not None and "model_name" not in model:
        model["model_name"] = _json_safe(model_name)
    uncertainty_method = raw.get("uncertainty_method")
    if uncertainty_method is not None and "uncertainty_method" not in model:
        model["uncertainty_method"] = _json_safe(uncertainty_method)
    return model


def _uncertainty_method(raw: Mapping) -> Optional[str]:
    value = raw.get("uncertainty_method")
    if isinstance(value, str) and value.strip():
        return value
    model_value = raw.get("model")
    if isinstance(model_value, Mapping):
        method = model_value.get("method")
        if isinstance(method, str) and method.strip():
            return method
    return None


def _source_metadata(raw: Mapping, consumed: set[str]) -> dict:
    return {
        str(key): _json_safe(value)
        for key, value in raw.items()
        if key not in consumed
    }


def _empty_failure(component_type: str, reason: str) -> dict:
    if component_type != "Brake Pad":
        reason = NON_BRAKE_FAILURE_REASON
    return {
        "available": False,
        "value": None,
        "risk_level": None,
        "horizon": None,
        "horizon_unit": None,
        "reason": reason,
        "source_metadata": {},
    }


def normalize_failure_probability(
    component_type: str,
    failure_probability: Any,
) -> dict:
    """Normalize failure probability without inventing missing values/horizons."""
    canonical_rul_unit(component_type)
    if component_type != "Brake Pad":
        return _empty_failure(component_type, NON_BRAKE_FAILURE_REASON)

    payload = _as_mapping(failure_probability)
    if payload is None:
        reason = (
            "failure_probability_missing"
            if failure_probability is None
            else "invalid_failure_probability_payload"
        )
        return _empty_failure(component_type, reason)

    if "failure_probability" not in payload and "risk_level" not in payload:
        return _empty_failure(component_type, "failure_probability_missing")

    probability = payload.get("failure_probability")
    risk_level = payload.get("risk_level")
    if not _is_finite_number(probability) or not (0.0 <= float(probability) <= 1.0):
        return _empty_failure(component_type, "invalid_failure_probability")
    if not isinstance(risk_level, str) or risk_level not in BRAKE_RISK_LEVELS:
        return _empty_failure(component_type, "invalid_failure_risk_level")

    return {
        "available": True,
        "value": float(probability),
        "risk_level": risk_level,
        "horizon": BRAKE_FAILURE_HORIZON_DAYS,
        "horizon_unit": "days",
        "reason": None,
        "source_metadata": _source_metadata(
            payload, {"failure_probability", "risk_level"}
        ),
    }


def _validate_interval(interval: Any) -> tuple[Optional[dict], Optional[str]]:
    mapping = _as_mapping(interval)
    if mapping is None:
        return None, "invalid_prediction_interval"
    lower = mapping.get("lower")
    upper = mapping.get("upper")
    if not _is_finite_number(lower) or not _is_finite_number(upper):
        return None, "invalid_prediction_interval"
    lower_f = float(lower)
    upper_f = float(upper)
    if lower_f < 0.0 or upper_f < 0.0 or lower_f > upper_f:
        return None, "invalid_prediction_interval"
    if "level" in mapping and mapping.get("level") is not None:
        level = mapping.get("level")
        if not _is_finite_number(level) or not (0.0 < float(level) < 1.0):
            return None, "invalid_prediction_interval"
    if "valid_samples" in mapping and mapping.get("valid_samples") is not None:
        samples = mapping.get("valid_samples")
        if (
            isinstance(samples, (bool, np.bool_))
            or not isinstance(samples, numbers.Real)
            or not math.isfinite(float(samples))
            or float(samples) < 0
            or int(float(samples)) != float(samples)
        ):
            return None, "invalid_prediction_interval"
    clean = _dict_copy(mapping)
    clean["lower"] = lower_f
    clean["upper"] = upper_f
    return clean, None


def _prediction_base(component_type: str) -> dict:
    return {
        "component_type": component_type,
        "available": False,
        "status": "unavailable",
        "value": None,
        "unit": canonical_rul_unit(component_type),
        "source_unit": None,
        "unit_inferred": False,
        "unit_source": "canonical_component",
        "is_zero": False,
        "interval": None,
        "uncertainty": None,
        "failure_probability": _empty_failure(
            component_type,
            NON_BRAKE_FAILURE_REASON
            if component_type != "Brake Pad"
            else "failure_probability_missing",
        ),
        "model": {},
        "uncertainty_method": None,
        "data_sufficiency": {},
        "quality_flags": [],
        "reasons": [],
        "explanation": {},
        "abnormal_flags": [],
        "details": {},
        "assumptions": [],
        "data_provenance": None,
        "uses_generated_training_data": None,
        "synthetic_data_caveat": None,
        "source_metadata": {},
    }


def _apply_common_prediction_fields(
    result: dict,
    raw: Mapping,
    consumed: set[str],
) -> None:
    component_type = result["component_type"]
    result["failure_probability"] = normalize_failure_probability(
        component_type, raw if component_type == "Brake Pad" else None
    )
    result["model"] = _model_metadata(raw)
    result["uncertainty_method"] = _uncertainty_method(raw)
    result["data_sufficiency"] = _dict_copy(raw.get("data_sufficiency"))
    result["quality_flags"] = _list_copy(raw.get("quality_flags"))
    result["reasons"] = _list_copy(raw.get("reasons"))
    result["explanation"] = _dict_copy(raw.get("explanation"))
    result["abnormal_flags"] = _list_copy(raw.get("abnormal_flags"))
    result["details"] = _dict_copy(raw.get("details"))
    result["assumptions"] = _list_copy(raw.get("assumptions"))
    provenance = raw.get("data_provenance")
    result["data_provenance"] = (
        _json_safe(provenance) if isinstance(provenance, str) and provenance.strip() else None
    )
    if "uses_generated_training_data" in raw:
        result["uses_generated_training_data"] = _json_safe(
            raw.get("uses_generated_training_data")
        )
    if "synthetic_data_caveat" in raw:
        result["synthetic_data_caveat"] = _json_safe(raw.get("synthetic_data_caveat"))
    result["source_metadata"] = _source_metadata(raw, consumed)


def _mark_unavailable(
    result: dict,
    reason: str,
    *,
    quality_flag: Optional[str] = None,
) -> dict:
    result["available"] = False
    result["status"] = "unavailable"
    result["value"] = None
    result["is_zero"] = False
    result["interval"] = None
    result["uncertainty"] = None
    _append_unique(result["reasons"], reason)
    if quality_flag is not None:
        _append_unique(result["quality_flags"], quality_flag)
    return result


def _normalize_generic_prediction(component_type: str, raw: Mapping) -> dict:
    result = _prediction_base(component_type)
    _apply_common_prediction_fields(result, raw, _GENERIC_CONSUMED_FIELDS)
    expected_unit = canonical_rul_unit(component_type)
    result["unit"] = expected_unit
    unit_value = raw.get("unit")
    result["source_unit"] = _json_safe(unit_value) if "unit" in raw else None

    availability_raw = raw.get("prediction_available")
    if not isinstance(availability_raw, (bool, np.bool_)):
        _mark_unavailable(result, "invalid_prediction_availability")
        return result
    available = bool(availability_raw)
    status_raw = raw.get("status")
    has_value = "prediction_value" in raw
    value_raw = raw.get("prediction_value")

    if not isinstance(status_raw, str) or status_raw not in ("ok", "insufficient_data"):
        _mark_unavailable(result, "invalid_prediction_status")
        return result

    if not available:
        if status_raw != "insufficient_data":
            _append_unique(result["reasons"], "inconsistent_prediction_availability")
            _append_unique(result["quality_flags"], "inconsistent_prediction_availability")
        if has_value and value_raw is not None:
            _append_unique(result["reasons"], "inconsistent_prediction_availability")
            _append_unique(result["quality_flags"], "inconsistent_prediction_availability")
        if unit_value is not None and unit_value != expected_unit:
            _append_unique(result["reasons"], "unit_mismatch")
            _append_unique(result["quality_flags"], "invalid_prediction_unit")
        _mark_unavailable(result, "prediction_unavailable")
        # Keep source insufficient reasons prominent; do not add a redundant
        # generic unavailable reason when the source already explained itself.
        if result["reasons"] and result["reasons"][-1] == "prediction_unavailable":
            result["reasons"].pop()
            if not result["reasons"]:
                _append_unique(result["reasons"], "prediction_unavailable")
        return result

    validation_reasons: list[str] = []
    validation_flags: list[str] = []
    if status_raw != "ok":
        validation_reasons.append("inconsistent_prediction_availability")
        validation_flags.append("inconsistent_prediction_availability")
    if not has_value or not _is_finite_number(value_raw) or float(value_raw) < 0.0:
        validation_reasons.append("invalid_prediction_value")
        validation_flags.append("invalid_prediction_value")
    if not isinstance(unit_value, str) or not unit_value.strip():
        validation_reasons.append("missing_prediction_unit")
        validation_flags.append("invalid_prediction_unit")
    elif unit_value != expected_unit:
        validation_reasons.append("unit_mismatch")
        validation_flags.append("invalid_prediction_unit")

    if validation_reasons:
        for reason in validation_reasons:
            _append_unique(result["reasons"], reason)
        for flag in validation_flags:
            _append_unique(result["quality_flags"], flag)
        return _mark_unavailable(result, validation_reasons[0])

    value = float(value_raw)
    result["available"] = True
    result["status"] = "available"
    result["value"] = value
    result["unit"] = expected_unit
    result["unit_inferred"] = False
    result["unit_source"] = "provided"
    result["is_zero"] = value == 0.0

    if "interval" in raw and raw.get("interval") is not None:
        interval, interval_error = _validate_interval(raw.get("interval"))
        if interval_error is not None:
            _append_unique(result["reasons"], interval_error)
            _append_unique(result["quality_flags"], "invalid_interval_dropped")
        else:
            result["interval"] = interval
    return result


def _brake_interval(raw: Mapping) -> tuple[Optional[dict], Optional[str], bool]:
    """Return (interval, error_reason, was_supplied)."""
    if "rul_interval" in raw and raw.get("rul_interval") is not None:
        interval, error = _validate_interval(raw.get("rul_interval"))
        if error is not None:
            return None, error, True
        return interval, None, True

    pairs = (
        ("lower_bound_days", "upper_bound_days"),
        ("rul_lower_bound", "rul_upper_bound"),
        ("lower_bound", "upper_bound"),
    )
    for lower_key, upper_key in pairs:
        if lower_key in raw or upper_key in raw:
            if lower_key not in raw or upper_key not in raw:
                return None, "incomplete_prediction_interval", True
            lower = raw.get(lower_key)
            upper = raw.get(upper_key)
            if not _is_finite_number(lower) or not _is_finite_number(upper):
                return None, "invalid_prediction_interval", True
            if float(lower) < 0.0 or float(upper) < 0.0 or float(lower) > float(upper):
                return None, "invalid_prediction_interval", True
            return {"lower": float(lower), "upper": float(upper)}, None, True
    return None, None, False


def _normalize_brake_prediction(component_type: str, raw: Mapping) -> dict:
    result = _prediction_base(component_type)
    _apply_common_prediction_fields(result, raw, _BRAKE_CONSUMED_FIELDS)
    expected_unit = "days"
    result["unit"] = expected_unit

    unit_key, unit_value = _safe_alias_value(raw, ("unit", "rul_unit"))
    if unit_key is None:
        # Check whether an alias is present but explicitly null.
        if "unit" in raw or "rul_unit" in raw:
            unit_key = "unit" if "unit" in raw else "rul_unit"
            unit_value = raw.get(unit_key)
        else:
            unit_value = None
    result["source_unit"] = _json_safe(unit_value) if unit_key is not None else None

    if "error" in raw and raw.get("error") is not None:
        result["details"]["source_error"] = _json_safe(raw.get("error"))
        _append_unique(result["reasons"], "prediction_error")
        return _mark_unavailable(result, "prediction_error")

    has_days = "predicted_rul_days" in raw
    has_rul = "predicted_rul" in raw
    if not has_days and not has_rul:
        return _mark_unavailable(result, "prediction_missing")

    days_raw = raw.get("predicted_rul_days")
    rul_raw = raw.get("predicted_rul")
    if has_days and not _is_finite_number(days_raw):
        return _mark_unavailable(result, "invalid_prediction_value", quality_flag="invalid_prediction_value")
    if has_rul and not _is_finite_number(rul_raw):
        return _mark_unavailable(result, "invalid_prediction_value", quality_flag="invalid_prediction_value")
    if has_days and has_rul:
        if abs(float(days_raw) - float(rul_raw)) > 1e-6:
            return _mark_unavailable(result, "inconsistent_rul_values", quality_flag="inconsistent_rul_values")
        value_raw = days_raw
        legacy_field = "predicted_rul_days"
    elif has_days:
        value_raw = days_raw
        legacy_field = "predicted_rul_days"
    else:
        value_raw = rul_raw
        legacy_field = "predicted_rul"

    if float(value_raw) < 0.0:
        return _mark_unavailable(result, "invalid_prediction_value", quality_flag="invalid_prediction_value")

    if unit_key is not None:
        if not isinstance(unit_value, str) or not unit_value.strip():
            return _mark_unavailable(result, "missing_prediction_unit", quality_flag="invalid_prediction_unit")
        if unit_value != expected_unit:
            return _mark_unavailable(result, "unit_mismatch", quality_flag="invalid_prediction_unit")
        unit_inferred = False
        unit_source = "provided"
    else:
        # Known legacy Brake Pad fields carry RUL in days. Inference is limited
        # to these unambiguous fields and is explicitly recorded.
        unit_inferred = True
        unit_source = f"legacy_field:{legacy_field}"

    value = float(value_raw)
    result["available"] = True
    result["status"] = "available"
    result["value"] = value
    result["unit"] = expected_unit
    result["unit_inferred"] = unit_inferred
    result["unit_source"] = unit_source
    result["is_zero"] = value == 0.0

    interval, interval_error, interval_supplied = _brake_interval(raw)
    if interval_error is not None:
        _append_unique(result["reasons"], interval_error)
        _append_unique(
            result["quality_flags"],
            "prediction_interval_incomplete"
            if interval_error == "incomplete_prediction_interval"
            else "invalid_interval_dropped",
        )
    elif interval_supplied:
        result["interval"] = interval

    uncertainty_keys = [key for key in ("uncertainty_days", "uncertainty") if key in raw]
    if uncertainty_keys:
        valid_values: list[float] = []
        invalid_uncertainty = False
        for key in uncertainty_keys:
            candidate = raw.get(key)
            if not _is_finite_number(candidate) or float(candidate) < 0.0:
                invalid_uncertainty = True
            else:
                valid_values.append(float(candidate))
        if invalid_uncertainty or (len(valid_values) == len(uncertainty_keys) and len(set(valid_values)) > 1):
            _append_unique(result["reasons"], "invalid_prediction_uncertainty")
            _append_unique(result["quality_flags"], "invalid_uncertainty_dropped")
        else:
            result["uncertainty"] = {
                "value": valid_values[0],
                "unit": "days",
                "metric": "standard_deviation",
            }
    return result


def normalize_prediction(component_type: str, prediction: Any) -> dict:
    """Normalize a component prediction result without mutating the input."""
    canonical_rul_unit(component_type)
    if prediction is None:
        result = _prediction_base(component_type)
        _append_unique(result["reasons"], "prediction_missing")
        return result
    raw = _as_mapping(prediction)
    if raw is None:
        result = _prediction_base(component_type)
        _append_unique(result["reasons"], "invalid_prediction_payload")
        _append_unique(result["quality_flags"], "invalid_prediction_payload")
        return result

    if component_type == "Brake Pad":
        has_generic = (
            "prediction_available" in raw
            or "prediction_value" in raw
            or ("status" in raw and "unit" in raw)
        )
        if has_generic:
            return _normalize_generic_prediction(component_type, raw)
        return _normalize_brake_prediction(component_type, raw)
    return _normalize_generic_prediction(component_type, raw)


def _unavailable_health_block(component_type: str, reason: str) -> dict:
    return {
        "component_type": component_type,
        "available": False,
        "status": "insufficient_data",
        "health_score": None,
        "health_status": UNAVAILABLE_HEALTH_STATUS,
        "confidence": None,
        "degradation": degradation_state(available=False, reason=reason),
        "health_indicators": [],
        "abnormal_flags": [],
        "data_sufficiency": {},
        "quality_flags": [reason],
        "reasons": [reason],
        "explanation": {"summary": "Component health result unavailable."},
        "assumptions": [],
        "strategy": {},
        "details": {},
        "data_provenance": None,
    }


def _health_availability(raw: Mapping) -> bool:
    if "status" in raw:
        if raw.get("status") == "ok":
            return _is_finite_number(raw.get("health_score"))
        if raw.get("status") == "insufficient_data":
            return False
    health_status = raw.get("health_status")
    if health_status in HEALTH_STATUSES:
        # Existing Brake Pad health-assessment response shape; preserve its
        # existing classification without recalculating.
        return True
    return False


def _normalize_health(component_type: str, health_result: Any) -> tuple[dict, bool]:
    if health_result is None:
        return _unavailable_health_block(component_type, "health_result_missing"), False
    raw = _as_mapping(health_result)
    if raw is None:
        return _unavailable_health_block(component_type, "invalid_health_payload"), False
    available = _health_availability(raw)
    safe = _dict_copy(raw)
    safe["available"] = available
    return safe, available


def _combined_provenance(health_block: Mapping, prediction_block: Mapping) -> str:
    candidates = []
    for value in (
        health_block.get("data_provenance"),
        prediction_block.get("data_provenance"),
    ):
        if isinstance(value, str) and value.strip() and value not in candidates:
            candidates.append(value)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        return "mixed_or_unspecified"
    return "unspecified"


def build_health_context(
    *,
    component_type: str,
    health_result: Any = None,
    prediction_result: Any = None,
    failure_probability: Any = None,
    context_metadata: Any = None,
) -> dict:
    """Combine existing health and prediction outputs without recalculation."""
    component_type = component_type.strip() if isinstance(component_type, str) else component_type
    canonical_rul_unit(component_type)
    health_block, health_available = _normalize_health(component_type, health_result)
    prediction_block = normalize_prediction(component_type, prediction_result)

    if failure_probability is not None:
        prediction_block["failure_probability"] = normalize_failure_probability(
            component_type, failure_probability
        )

    prediction_available = bool(prediction_block.get("available"))
    if health_available and prediction_available:
        context_status = "complete"
    elif health_available:
        context_status = "health_only"
    elif prediction_available:
        context_status = "prediction_only"
    else:
        context_status = "insufficient_data"

    if isinstance(health_result, Mapping) and "degradation" in health_result:
        degradation_raw = health_result.get("degradation")
        if isinstance(degradation_raw, Mapping):
            degradation_block = _dict_copy(degradation_raw)
        elif degradation_raw is None:
            degradation_block = degradation_state(
                available=False,
                reason="degradation_unavailable" if health_available else "health_unavailable",
            )
        else:
            degradation_block = degradation_state(
                available=False,
                reason="invalid_degradation_payload",
            )
    else:
        degradation_block = degradation_state(
            available=False,
            reason="degradation_unavailable" if health_available else "health_unavailable",
        )

    reasons: list = []
    quality_flags: list = []
    assumptions: list = []
    data_gaps: list = []
    conflicts: list = []
    _append_list_unique(reasons, health_block.get("reasons"))
    _append_list_unique(reasons, prediction_block.get("reasons"))
    _append_list_unique(quality_flags, health_block.get("quality_flags"))
    _append_list_unique(quality_flags, prediction_block.get("quality_flags"))
    _append_list_unique(assumptions, health_block.get("assumptions"))
    _append_list_unique(assumptions, prediction_block.get("assumptions"))
    _append_list_unique(data_gaps, health_block.get("data_gaps"))
    _append_list_unique(data_gaps, health_block.get("reasons"))
    _append_list_unique(data_gaps, prediction_block.get("reasons"))
    _append_list_unique(conflicts, health_block.get("conflicts"))

    explanation = {
        "health": _json_safe(health_block.get("explanation")),
        "prediction": _json_safe(prediction_block.get("explanation")),
        "integration_note": _INTEGRATION_NOTE,
    }

    context = {
        "component_type": component_type,
        "context_status": context_status,
        "health": health_block,
        "prediction": prediction_block,
        "degradation": degradation_block,
        "data_gaps": data_gaps,
        "conflicts": conflicts,
        "quality_flags": quality_flags,
        "reasons": reasons,
        "explanation": explanation,
        "assumptions": assumptions,
        "data_provenance": _combined_provenance(health_block, prediction_block),
        "context_metadata": _dict_copy(context_metadata),
    }
    return to_jsonable(context)


__all__ = [
    "BRAKE_FAILURE_HORIZON_DAYS",
    "CANONICAL_RUL_UNITS",
    "NON_BRAKE_FAILURE_REASON",
    "build_health_context",
    "canonical_rul_unit",
    "normalize_failure_probability",
    "normalize_prediction",
]
