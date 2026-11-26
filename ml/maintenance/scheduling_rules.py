"""Deterministic maintenance scheduling rules.

Pure logic: no FastAPI, no database, no LLM imports. Inputs are the persisted
Health Assessment fields; missing/invalid values are never treated as zero or
as healthy. Quantitative risk indicators always override healthier labels.

Thresholds reuse the existing Health Assessment rules:
  failure probability 0.90 / 0.70 / 0.40
  RUL 7 / 15 / 30 days
  project-configured brake-pad thickness threshold 3.5 mm (NOT a universal spec)

New thresholds (scheduling-only):
  stale assessment age (default 600 s = 10 prediction cycles at 60 s)
  newer-data grace period (default 120 s = 2 prediction cycles)
"""

import math
from datetime import datetime

CRITICAL_PROB = 0.90
HIGH_PROB = 0.70
MEDIUM_PROB = 0.40

CRITICAL_RUL_DAYS = 7.0
WARNING_RUL_DAYS = 15.0
HORIZON_RUL_DAYS = 30.0

# Project-configured threshold from ml/health/health_rules.py. It is a project
# setting, not a manufacturer or universal brake-pad specification.
PROJECT_THICKNESS_THRESHOLD_MM = 3.5

STALE_SECONDS_DEFAULT = 600
GRACE_SECONDS_DEFAULT = 120

VALID_HEALTH = ("HEALTHY", "GOOD", "WARNING", "CRITICAL")
VALID_RISK = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
VALID_CONFIDENCE = ("HIGH", "MEDIUM", "LOW")

PRIORITY_ORDER = {"URGENT": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "MONITOR": 4}

ACTIONS = {
    "URGENT": (
        "Urgent inspection recommended. Restrict vehicle operation pending "
        "inspection by qualified personnel. Replacement should be determined "
        "by a qualified technician."
    ),
    "HIGH": (
        "Schedule an inspection within 24 hours. Verify component condition "
        "against manufacturer specifications before continued use."
    ),
    "MEDIUM": (
        "Inspect within 7 days and verify component condition against "
        "manufacturer specifications."
    ),
    "LOW": "Inspect at the next scheduled service.",
    "MONITOR": "No immediate maintenance. Continue routine monitoring.",
}

WINDOWS = {
    "URGENT": ("IMMEDIATE", 1),
    "HIGH": ("WITHIN_24_HOURS", 1),
    "MEDIUM": ("WITHIN_7_DAYS", 7),
    "LOW": ("NEXT_SERVICE", 30),
    "MONITOR": ("NO_ACTION", None),
}

DISCLAIMER = (
    "Decision support only for simulated prototype data; confirm component "
    "condition with a qualified technician and manufacturer specifications."
)


def _as_finite(value, lo=None, hi=None):
    """Return (number, invalid_flag). None stays None (never coerced to 0)."""
    if value is None or isinstance(value, bool):
        return None, False
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None, True
    if not math.isfinite(number):
        return None, True
    if lo is not None and number < lo:
        return None, True
    if hi is not None and number > hi:
        return None, True
    return number, False


def _normalize(value, allowed):
    if not isinstance(value, str):
        return None, False
    text = value.strip().upper()
    if text in allowed:
        return text, False
    return None, True


def parse_json_list(raw):
    """Parse stored JSON list defensively. Returns (items, unparseable)."""
    import json

    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return [], False
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return [], True
    if isinstance(parsed, list):
        return [str(item) for item in parsed], False
    if isinstance(parsed, str):
        return [parsed], False
    return [], True


def assess_staleness(created_at, now, latest_reading_timestamp=None,
                     stale_seconds=STALE_SECONDS_DEFAULT,
                     grace_seconds=GRACE_SECONDS_DEFAULT):
    """Staleness: age-based, or newer sensor data beyond the grace period.

    A reading merely newer than the assessment (e.g. one 5 s ingestion cycle)
    does not make it stale.
    """
    if created_at is None:
        return True, "missing_created_at", None
    age = (now - created_at).total_seconds()
    reasons = []
    if age > stale_seconds:
        reasons.append("age_exceeded")
    if latest_reading_timestamp is not None:
        newer = (latest_reading_timestamp - created_at).total_seconds()
        if newer > grace_seconds:
            reasons.append("newer_data_beyond_grace")
    return bool(reasons), "+".join(reasons) if reasons else None, int(age)


def _band(health, prob, rul, lower, risk, confidence, twin,
          has_gaps, has_conflicts, sensor_escalation, high_uncertainty,
          has_flags):
    """Worst-case precedence. Quantitative signals can raise but never lower."""
    # URGENT
    if (health == "CRITICAL" or risk == "CRITICAL"
            or (prob is not None and prob >= CRITICAL_PROB)
            or (rul is not None and rul <= CRITICAL_RUL_DAYS)
            or sensor_escalation):
        return "URGENT"
    # HIGH
    if (risk == "HIGH"
            or (prob is not None and prob >= HIGH_PROB)
            or (rul is not None and rul <= WARNING_RUL_DAYS)
            or (rul is not None and lower is not None
                and rul <= HORIZON_RUL_DAYS and lower < WARNING_RUL_DAYS)):
        return "HIGH"
    # MEDIUM
    if (health == "WARNING"
            or risk == "MEDIUM"
            or (twin == "WARNING" and health == "GOOD")
            or (health == "GOOD" and (confidence == "LOW" or high_uncertainty))):
        return "MEDIUM"
    # MONITOR (strict: healthy, high confidence, clean metadata, twin HEALTHY)
    if (health == "HEALTHY" and confidence == "HIGH" and not has_gaps
            and not has_conflicts and not high_uncertainty and not has_flags
            and twin == "HEALTHY"):
        return "MONITOR"
    # LOW: explicitly good, low confidence, or metadata problems; and the
    # conservative fallback when the health label is unknown/unexpected.
    return "LOW"


def evaluate_assessment(
    *,
    health_status,
    failure_probability,
    predicted_rul,
    lower_bound,
    uncertainty,
    upper_bound,
    confidence,
    risk_level,
    digital_twin_health_score,
    digital_twin_status,
    data_gaps_raw,
    conflict_flags_raw,
    created_at,
    now,
    latest_reading_timestamp=None,
    stale_seconds=STALE_SECONDS_DEFAULT,
    grace_seconds=GRACE_SECONDS_DEFAULT,
):
    """Return a structured, deterministic scheduling evaluation."""
    flags = []

    health, bad_health = _normalize(health_status, VALID_HEALTH)
    if bad_health:
        flags.append("unexpected_health_status")
    risk, bad_risk = _normalize(risk_level, VALID_RISK)
    if bad_risk:
        flags.append("unexpected_risk_level")
    conf, bad_conf = _normalize(confidence, VALID_CONFIDENCE)
    if bad_conf:
        flags.append("unexpected_confidence")
    twin, _ = _normalize(digital_twin_status, VALID_HEALTH)

    prob, bad_prob = _as_finite(failure_probability, 0.0, 1.0)
    rul, bad_rul = _as_finite(predicted_rul, 0.0)
    lower, bad_lower = _as_finite(lower_bound, 0.0)
    unc, bad_unc = _as_finite(uncertainty, 0.0)
    upper, bad_upper = _as_finite(upper_bound, 0.0)
    twin_score, bad_twin = _as_finite(digital_twin_health_score, 0.0, 100.0)
    for name, bad in (("failure_probability", bad_prob), ("predicted_rul", bad_rul),
                      ("lower_bound", bad_lower), ("uncertainty", bad_unc),
                      ("upper_bound", bad_upper),
                      ("digital_twin_health_score", bad_twin)):
        if bad:
            flags.append(f"invalid:{name}")

    data_gaps, gaps_unparseable = parse_json_list(data_gaps_raw)
    conflicts, conflicts_unparseable = parse_json_list(conflict_flags_raw)
    if gaps_unparseable or conflicts_unparseable:
        flags.append("unparseable_metadata")
    has_gaps = bool(data_gaps) or gaps_unparseable
    has_conflicts = bool(conflicts) or conflicts_unparseable
    sensor_escalation = [c for c in conflicts if c.startswith("sensor_escalation")]

    # High uncertainty never changes the band; it only lowers confidence.
    high_uncertainty = False
    if unc is not None and rul is not None:
        width = (upper - lower) if (upper is not None and lower is not None) else None
        if (rul > 0 and unc > 0.5 * rul) or (width is not None and width > rul):
            high_uncertainty = True
    if high_uncertainty:
        flags.append("high_uncertainty")

    any_signal = any(v is not None for v in (prob, rul, twin_score)) or health is not None
    if not any_signal:
        return {
            "insufficient": True,
            "reason": "insufficient_data",
            "flags": sorted(set(flags)),
        }

    if health is None:
        # Unknown/missing label: never treat as healthy. Derive from
        # quantitative signals only; fall back to LOW (not MONITOR).
        priority = _band(None, prob, rul, lower, risk, conf, twin,
                         has_gaps=True, has_conflicts=has_conflicts,
                         sensor_escalation=sensor_escalation,
                         high_uncertainty=high_uncertainty,
                         has_flags=True)
        if PRIORITY_ORDER[priority] == PRIORITY_ORDER["MONITOR"]:
            priority = "LOW"
    else:
        priority = _band(health, prob, rul, lower, risk, conf, twin,
                         has_gaps, has_conflicts, sensor_escalation,
                         high_uncertainty, bool(flags))
        # A low RUL with low probability conflicts: surfaced as evidence; the
        # HIGH band already applies via the RUL rule.

    stale, stale_reason, freshness = assess_staleness(
        created_at, now, latest_reading_timestamp, stale_seconds, grace_seconds)
    if stale:
        flags.append("stale_assessment")

    # Confidence: never improved by missing data; capped when stale.
    final_conf = conf or "LOW"
    if final_conf == "HIGH" and (stale or has_gaps or has_conflicts
                                 or high_uncertainty or flags):
        final_conf = "MEDIUM"

    action = ACTIONS[priority]
    window, upper_days = WINDOWS[priority]
    evidence = build_evidence(
        health=health, prob=prob, rul=rul, lower=lower, upper=upper, unc=unc,
        risk=risk, twin=twin, twin_score=twin_score, confidence=final_conf,
        data_gaps=data_gaps, conflicts=conflicts, sensor_escalation=sensor_escalation,
        stale=stale, stale_reason=stale_reason, freshness=freshness,
        flags=sorted(set(flags)), high_uncertainty=high_uncertainty,
    )

    return {
        "insufficient": False,
        "priority": priority,
        "priority_rank": PRIORITY_ORDER[priority],
        "confidence": final_conf,
        "stale_assessment": stale,
        "stale_reason": stale_reason,
        "freshness_seconds": freshness,
        "has_data_gaps": has_gaps,
        "has_conflicts": has_conflicts,
        "high_uncertainty": high_uncertainty,
        "sensor_escalation": sensor_escalation,
        "action": action,
        "maintenance_window": window,
        "window_upper_days": upper_days,
        "data_gaps": data_gaps,
        "conflicts": conflicts,
        "flags": sorted(set(flags)),
        "evidence": evidence,
        "disclaimer": DISCLAIMER,
    }


def build_evidence(**kwargs):
    """Deterministic evidence strings drawn from stored values only."""
    rows = []
    if kwargs["health"]:
        rows.append(f"health_status={kwargs['health']}")
    if kwargs["prob"] is not None:
        risk = f" risk_level={kwargs['risk']}" if kwargs["risk"] else ""
        rows.append(f"failure_probability={kwargs['prob']:.4f}{risk}")
    if kwargs["rul"] is not None:
        interval = ""
        if kwargs["lower"] is not None and kwargs["upper"] is not None:
            interval = f" (interval {kwargs['lower']:.2f}-{kwargs['upper']:.2f})"
        rows.append(f"predicted_rul_days={kwargs['rul']:.2f}{interval}")
    if kwargs["unc"] is not None:
        rows.append(f"uncertainty_days={kwargs['unc']:.2f} confidence={kwargs['confidence']}")
    if kwargs["twin"]:
        score = (f" score={kwargs['twin_score']:.2f}"
                 if kwargs["twin_score"] is not None else "")
        rows.append(f"digital_twin={kwargs['twin']}{score}")
    for item in kwargs["sensor_escalation"]:
        rows.append(f"project_threshold:{item} (project-configured, not a universal spec)")
    for item in kwargs["conflicts"]:
        if not item.startswith("sensor_escalation"):
            rows.append(f"conflict:{item}")
    for item in kwargs["data_gaps"]:
        rows.append(f"data_gap:{item}")
    if kwargs["stale"]:
        rows.append(f"staleness:{kwargs['stale_reason']}"
                    f" (age {kwargs['freshness']}s)")
    for flag in kwargs["flags"]:
        if flag not in ("stale_assessment", "high_uncertainty"):
            rows.append(f"flag:{flag}")
    if kwargs["high_uncertainty"]:
        rows.append("uncertainty: wide RUL interval, estimate is advisory")
    return rows


def _desc_key(value):
    return (0, -value) if value is not None else (1, 0.0)


def _asc_key(value):
    return (0, value) if value is not None else (1, 0.0)


def ranking_key(item):
    """Total deterministic order: band, p desc, RUL asc, twin score asc,
    assessment timestamp asc, vehicle ID, component ID. Nulls last."""
    ts = item.get("created_at")
    return (
        item.get("priority_rank", PRIORITY_ORDER["MONITOR"]),
        _desc_key(item.get("failure_probability")),
        _asc_key(item.get("predicted_rul")),
        _asc_key(item.get("digital_twin_health_score")),
        (0, ts) if ts is not None else (1, datetime.min),
        str(item.get("vehicle_id", "")),
        item.get("component_id", 0),
    )


def rank_recommendations(items):
    return sorted(items, key=ranking_key)
