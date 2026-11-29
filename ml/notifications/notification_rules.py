"""Deterministic notification rules.

Pure logic: no FastAPI, no database, no LLM imports.
"""

SEVERITY_ORDER = {"INFO": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
VALID_SEVERITIES = tuple(SEVERITY_ORDER.keys())
VALID_STATES = ("UNREAD", "READ", "ACKNOWLEDGED", "RESOLVED")
TERMINAL_STATES = ("RESOLVED",)

TRANSITIONS = {
    "UNREAD": {"READ", "ACKNOWLEDGED", "RESOLVED"},
    "READ": {"ACKNOWLEDGED", "RESOLVED"},
    "ACKNOWLEDGED": {"RESOLVED"},
    "RESOLVED": set(),
}

STALE_TELEMETRY_SECONDS = 300
VERY_STALE_TELEMETRY_SECONDS = 3600
INSUFFICIENT_READINGS_THRESHOLD = 20
STALE_ASSESSMENT_SECONDS = 600
COST_INCREASE_PERCENT = 0.20
COST_THRESHOLD_DEFAULT = 100000.0


def severity_rank(severity):
    return SEVERITY_ORDER.get((severity or "").upper(), -1)


def higher_severity(a, b):
    if severity_rank(a) >= severity_rank(b):
        return a
    return b


def transition_allowed(old, new):
    old = (old or "").strip().upper()
    new = (new or "").strip().upper()
    if old not in TRANSITIONS:
        return False
    return new in TRANSITIONS[old]


def is_terminal(state):
    return (state or "").strip().upper() in TERMINAL_STATES


def health_severity(health_status, failure_probability, high_uncertainty=False,
                    has_gaps=False, sensor_escalation=False):
    status = (health_status or "").strip().upper()
    sev = "INFO"
    if status == "CRITICAL":
        sev = "CRITICAL"
    elif status == "WARNING":
        sev = "HIGH"
    elif status == "GOOD":
        sev = "LOW"
    elif status == "HEALTHY":
        sev = "INFO"
    if failure_probability is not None:
        try:
            p = float(failure_probability)
            if p >= 0.90:
                sev = max(sev, "CRITICAL", key=severity_rank)
            elif p >= 0.70:
                sev = max(sev, "HIGH", key=severity_rank)
            elif p >= 0.40:
                sev = max(sev, "MEDIUM", key=severity_rank)
        except (TypeError, ValueError):
            pass
    if sensor_escalation:
        sev = max(sev, "HIGH", key=severity_rank)
    if high_uncertainty:
        sev = max(sev, "MEDIUM", key=severity_rank)
    if has_gaps:
        sev = max(sev, "MEDIUM", key=severity_rank)
    return sev


def maintenance_severity(priority, predicted_rul=None):
    p = (priority or "").strip().upper()
    if p == "URGENT":
        sev = "CRITICAL"
    elif p == "HIGH":
        sev = "HIGH"
    elif p == "MEDIUM":
        sev = "MEDIUM"
    elif p == "LOW":
        sev = "LOW"
    else:
        sev = "INFO"
    if predicted_rul is not None:
        try:
            rul = float(predicted_rul)
            if rul <= 0:
                sev = max(sev, "CRITICAL", key=severity_rank)
            elif rul <= 7:
                sev = max(sev, "CRITICAL", key=severity_rank)
            elif rul <= 15:
                sev = max(sev, "HIGH", key=severity_rank)
        except (TypeError, ValueError):
            pass
    return sev


def data_severity(code, age_seconds=None):
    if code in ("insufficient_data", "no_health_assessment", "no_sensor_data"):
        return "HIGH"
    if code == "stale_telemetry":
        if age_seconds is not None and age_seconds > VERY_STALE_TELEMETRY_SECONDS:
            return "HIGH"
        return "MEDIUM"
    if code in ("stale_assessment", "high_uncertainty"):
        return "MEDIUM"
    return "LOW"


def vendor_severity(code):
    if code == "no_eligible_vendor":
        return "HIGH"
    if code in ("stale_vendor_recommendation", "vendor_data_discrepancy"):
        return "MEDIUM"
    return "LOW"


def procurement_severity(status, stale=False):
    s = (status or "").strip().upper()
    if s == "REJECTED":
        return "HIGH"
    if s == "PENDING_APPROVAL":
        return "MEDIUM"
    if s == "APPROVED":
        return "LOW"
    if s == "CANCELLED":
        return "LOW"
    if stale:
        return "MEDIUM"
    return "INFO"


def cost_severity(increase_percent=None, total=None, threshold=COST_THRESHOLD_DEFAULT):
    if increase_percent is not None and increase_percent >= COST_INCREASE_PERCENT:
        return "MEDIUM"
    if total is not None:
        try:
            if float(total) >= threshold:
                return "MEDIUM"
        except (TypeError, ValueError):
            pass
    return "INFO"


def base_key(category, vehicle_id, component_id, event_code):
    v = "fleet" if vehicle_id is None else str(vehicle_id)
    c = "all" if component_id is None else str(component_id)
    return f"{category}:{v}:{c}:{event_code}"
