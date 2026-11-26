"""Deterministic health classification rules for the Health Assessment Agent.

Pure logic: no FastAPI, no database, no SHAP, no LLM imports.
All inputs are plain floats/strings; missing values are passed as None
and never silently converted to zero.
"""

import math

CRITICAL_PROB = 0.90
HIGH_PROB = 0.70
MEDIUM_PROB = 0.40

CRITICAL_RUL_DAYS = 7.0
WARNING_RUL_DAYS = 15.0
HORIZON_RUL_DAYS = 30.0
HEALTHY_RUL_DAYS = 60.0

# Sensor escalation thresholds, verified against
# backend/app/services/digital_twin_service.py:
#   critical thickness ~= 3mm, temperature penalty above 100C.
THICKNESS_ESCALATION_MM = 3.5
TEMPERATURE_ESCALATION_C = 100.0

VALID_STATUSES = ("HEALTHY", "GOOD", "WARNING", "CRITICAL")
VALID_CONFIDENCE = ("HIGH", "MEDIUM", "LOW")

URGENCY_MAP = {
    "HEALTHY": "Continue routine monitoring.",
    "GOOD": "Schedule inspection at the next service.",
    "WARNING": "Inspect soon and plan maintenance.",
    "CRITICAL": (
        "Immediate inspection is recommended. Restrict vehicle operation "
        "until the component is assessed by qualified personnel."
    ),
}


def _is_finite_number(value):
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def validate_required_inputs(predicted_rul, uncertainty, lower_bound,
                             upper_bound, failure_probability):
    """Return a list of data-gap strings for invalid/missing required inputs."""
    gaps = []
    for name, value in (
        ("predicted_rul", predicted_rul),
        ("uncertainty", uncertainty),
        ("lower_bound", lower_bound),
        ("upper_bound", upper_bound),
        ("failure_probability", failure_probability),
    ):
        if value is None or not _is_finite_number(value):
            gaps.append(f"missing_or_invalid:{name}")
    if failure_probability is not None and _is_finite_number(failure_probability):
        if not 0.0 <= float(failure_probability) <= 1.0:
            gaps.append("out_of_range:failure_probability")
    for name, value in (("predicted_rul", predicted_rul),
                        ("uncertainty", uncertainty)):
        if value is not None and _is_finite_number(value) and float(value) < 0:
            gaps.append(f"negative:{name}")
    return gaps


def _escalate_once(status):
    order = ["HEALTHY", "GOOD", "WARNING", "CRITICAL"]
    idx = order.index(status)
    return order[min(idx + 1, 3)]


def classify_health(predicted_rul, failure_probability, lower_bound,
                    digital_twin_status=None, thickness=None,
                    temperature=None, uncertainty=None, upper_bound=None):
    """Deterministic classifier. Returns dict with status, confidence,
    urgency, conflicts, data_gaps, sensor_escalation, survival_score_30d."""
    data_gaps = []
    conflicts = []
    for name, value in (("predicted_rul", predicted_rul),
                        ("failure_probability", failure_probability),
                        ("lower_bound", lower_bound)):
        if value is None or not _is_finite_number(value):
            data_gaps.append(f"missing_or_invalid:{name}")

    if data_gaps:
        raise ValueError(f"Missing required inputs: {data_gaps}")

    rul = float(predicted_rul)
    prob = float(failure_probability)
    lower = float(lower_bound)
    twin = (digital_twin_status or "").upper() or None

    # ---- Base classification (explicit precedence: CRITICAL first) ----
    if prob >= CRITICAL_PROB or (rul <= CRITICAL_RUL_DAYS and prob >= HIGH_PROB):
        status = "CRITICAL"
    elif (prob >= HIGH_PROB or rul <= WARNING_RUL_DAYS
          or (rul <= HORIZON_RUL_DAYS and lower < WARNING_RUL_DAYS)
          or prob >= MEDIUM_PROB):
        status = "WARNING"
    elif (WARNING_RUL_DAYS < rul <= HEALTHY_RUL_DAYS) or twin == "WARNING":
        status = "GOOD"
    elif prob < MEDIUM_PROB and rul > HEALTHY_RUL_DAYS and twin == "HEALTHY":
        status = "HEALTHY"
    elif prob < MEDIUM_PROB and rul > HEALTHY_RUL_DAYS:
        # No twin corroboration available -> conservative GOOD, not HEALTHY.
        status = "GOOD"
        data_gaps.append("missing_or_unhealthy_digital_twin:healthy_requires_twin_HEALTHY")
    else:
        status = "GOOD"

    # ---- Conflict detection (worst-case floors) ----
    if rul <= WARNING_RUL_DAYS and prob < MEDIUM_PROB:
        conflicts.append("rul_probability_mismatch:low_rul_low_probability")
        if status in ("HEALTHY", "GOOD"):
            status = "WARNING"
    if prob >= HIGH_PROB and rul > HEALTHY_RUL_DAYS:
        conflicts.append("high_probability_high_rul:trust_probability")
        if status in ("HEALTHY", "GOOD"):
            status = "WARNING"
    if twin == "HEALTHY" and prob >= CRITICAL_PROB:
        conflicts.append("twin_probability_mismatch:healthy_twin_critical_risk")
        status = "CRITICAL"

    # ---- Uncertainty handling (never improves status) ----
    unc = float(uncertainty) if _is_finite_number(uncertainty) else None
    up = float(upper_bound) if _is_finite_number(upper_bound) else None
    high_uncertainty = False
    if unc is not None:
        width = (up - lower) if up is not None else None
        if (rul > 0 and unc > 0.5 * rul) or (width is not None and width > rul):
            high_uncertainty = True
    if high_uncertainty:
        conflicts.append("high_uncertainty:rul_estimate_uncertain")
        if status == "HEALTHY":
            status = "GOOD"
        confidence = "LOW"
    elif unc is None:
        confidence = "MEDIUM"
        data_gaps.append("missing_or_invalid:uncertainty_for_confidence")
    else:
        ratio = unc / rul if rul > 0 else 1.0
        if ratio <= 0.15 and not data_gaps:
            confidence = "HIGH"
        elif ratio <= 0.5:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

    # ---- Sensor corroboration (escalate max one level, never on missing) ----
    sensor_escalation = None
    escalate = False
    if _is_finite_number(thickness) and float(thickness) <= THICKNESS_ESCALATION_MM:
        escalate = True
        sensor_escalation = f"thickness_mm={float(thickness)}<=3.5"
    if _is_finite_number(temperature) and float(temperature) > TEMPERATURE_ESCALATION_C:
        escalate = True
        trig = f"temperature_c={float(temperature)}>100"
        sensor_escalation = trig if sensor_escalation is None else sensor_escalation + f";{trig}"
    if escalate:
        new_status = _escalate_once(status)
        if new_status != status:
            conflicts.append(f"sensor_escalation:{sensor_escalation}")
        status = new_status

    survival_score_30d = round(100.0 * (1.0 - max(0.0, min(1.0, prob))), 2)

    return {
        "health_status": status,
        "urgency": URGENCY_MAP[status],
        "confidence": confidence,
        "conflicts": conflicts,
        "data_gaps": data_gaps,
        "sensor_escalation": sensor_escalation,
        "survival_score_30d": survival_score_30d,
    }
