"""Deterministic predictive maintenance cost forecasting rules.

Pure logic: no FastAPI, no database, no LLM imports. All monetary values are
prototype placeholders until verified vendor quotes are supplied.

Scenarios (cumulative 30/60/90 day horizons):
  optimistic   - URGENT events only (minimum-maintenance view).
  expected     - all actionable events (URGENT/HIGH/MEDIUM/LOW).
  conservative - expected + extra verification inspections + MONITOR inspections
                 + a configurable contingency allowance.
"""

import json
import math
from datetime import datetime

HORIZONS = (30, 60, 90)
SCENARIOS = ("optimistic", "expected", "conservative")
ACTIONABLE_PRIORITIES = ("URGENT", "HIGH", "MEDIUM", "LOW")


def _num(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(n):
        return None
    return n


def expected_maintenance_days(predicted_rul, window_upper_days):
    """Expected day the maintenance spend occurs (capped at 90)."""
    if predicted_rul is not None and window_upper_days is not None:
        days = min(predicted_rul, window_upper_days)
    elif predicted_rul is not None:
        days = predicted_rul
    elif window_upper_days is not None:
        days = window_upper_days
    else:
        return None
    days = int(math.ceil(days))
    if days < 0:
        days = 0
    if days > 90:
        days = 90
    return days


def is_high_uncertainty(uncertainty, predicted_rul, lower_bound, upper_bound):
    unc = _num(uncertainty)
    rul = _num(predicted_rul)
    if unc is None or rul is None or rul <= 0:
        return False
    lower = _num(lower_bound)
    upper = _num(upper_bound)
    width = (upper - lower) if (upper is not None and lower is not None) else None
    if unc > 0.5 * rul:
        return True
    if width is not None and width > rul:
        return True
    return False


def event_type_for_priority(priority):
    if priority in ("URGENT", "HIGH"):
        return "replacement"
    return "inspection"


def cost_for_event(profile, event_type):
    if event_type == "replacement":
        return float(profile.get("replacement_part_cost", 0.0)) \
            + float(profile.get("labor_cost", 0.0)) \
            + float(profile.get("additional_service_cost", 0.0))
    return float(profile.get("inspection_cost", 0.0))


def get_cost_profile(assumptions, component_type):
    components = assumptions.get("components", {}) or {}
    if component_type in components:
        return components[component_type]
    return assumptions.get("default_component", {}) or {}


def build_events(recommendations, assumptions, scenario, horizons):
    """Return (events, beyond_horizon). recommendations: list of dicts.

    Each recommendation is the latest persisted recommendation per component.
    """
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    horizons = tuple(sorted(set(horizons)))
    max_horizon = max(horizons) if horizons else 90
    currency = assumptions.get("currency", "USD")
    events = []
    beyond_horizon = []
    extra_inspection_keys = set()

    for rec in recommendations:
        priority = (rec.get("maintenance_priority") or rec.get("priority") or "").upper()
        # Scenario inclusion
        if scenario == "optimistic" and priority != "URGENT":
            continue
        if scenario == "expected" and priority == "MONITOR":
            continue
        # conservative includes everything

        profile = get_cost_profile(assumptions, rec.get("component_type"))
        missing_rul = rec.get("predicted_rul") is None
        expected_days = expected_maintenance_days(
            rec.get("predicted_rul"), rec.get("window_upper_days"))
        if expected_days is None:
            expected_days = 90
            missing_rul = True

        event_type = event_type_for_priority(priority)
        cost = cost_for_event(profile, event_type)

        high_unc = is_high_uncertainty(
            rec.get("uncertainty"), rec.get("predicted_rul"),
            rec.get("lower_bound"), rec.get("upper_bound"))
        stale = bool(rec.get("stale_assessment"))
        is_monitor = (priority == "MONITOR")

        horizons_included = [h for h in horizons if expected_days <= h]
        beyond = expected_days > max_horizon

        reasoning_parts = []
        if rec.get("health_status"):
            reasoning_parts.append(f"health {rec['health_status']}")
        if rec.get("predicted_rul") is not None:
            reasoning_parts.append(f"RUL {rec['predicted_rul']:.2f} days")
        if rec.get("failure_probability") is not None:
            reasoning_parts.append(
                f"failure probability {rec['failure_probability']:.4f}")
        if rec.get("risk_level"):
            reasoning_parts.append(f"risk {rec['risk_level']}")
        if rec.get("maintenance_window"):
            reasoning_parts.append(f"window {rec['maintenance_window']}")
        if missing_rul:
            reasoning_parts.append("RUL missing: timing estimated from window")
        if stale:
            reasoning_parts.append("stale assessment: refresh before acting")
        if high_unc:
            reasoning_parts.append("high uncertainty: estimate is advisory")

        event = {
            "vehicle_id": rec.get("vehicle_id"),
            "vehicle_identifier": rec.get("vehicle_identifier"),
            "component_id": rec.get("component_id"),
            "component_serial_number": rec.get("component_serial_number"),
            "component_type": rec.get("component_type"),
            "health_status": rec.get("health_status"),
            "predicted_rul_days": rec.get("predicted_rul"),
            "failure_probability": rec.get("failure_probability"),
            "risk_level": rec.get("risk_level"),
            "maintenance_priority": priority,
            "maintenance_window": rec.get("maintenance_window"),
            "forecast_event": event_type,
            "estimated_cost": round(cost, 2),
            "expected_within_days": expected_days,
            "horizons": horizons_included,
            "beyond_horizon": beyond,
            "reasoning": "; ".join(reasoning_parts) if reasoning_parts else "No supporting evidence.",
            "stale_assessment": stale,
            "confidence": rec.get("confidence"),
            "recommendation_status": rec.get("status"),
            "cost_assumption_notes": profile.get("notes"),
            "currency": currency,
        }
        if beyond:
            beyond_horizon.append(event)
        else:
            events.append(event)

        # Conservative: at most one extra verification inspection per component,
        # only when the base event is a replacement and the component is risky.
        if (scenario == "conservative" and event_type == "replacement"
                and (high_unc or stale)):
            key = (rec.get("vehicle_id"), rec.get("component_id"))
            if key not in extra_inspection_keys:
                extra_inspection_keys.add(key)
                extra_cost = float(profile.get("inspection_cost", 0.0))
                extra_event = {
                    "vehicle_id": rec.get("vehicle_id"),
                    "vehicle_identifier": rec.get("vehicle_identifier"),
                    "component_id": rec.get("component_id"),
                    "component_serial_number": rec.get("component_serial_number"),
                    "component_type": rec.get("component_type"),
                    "health_status": rec.get("health_status"),
                    "predicted_rul_days": rec.get("predicted_rul"),
                    "failure_probability": rec.get("failure_probability"),
                    "risk_level": rec.get("risk_level"),
                    "maintenance_priority": priority,
                    "maintenance_window": rec.get("maintenance_window"),
                    "forecast_event": "inspection",
                    "estimated_cost": round(extra_cost, 2),
                    "expected_within_days": 90,
                    "horizons": [h for h in horizons if 90 <= h],
                    "beyond_horizon": False,
                    "reasoning": "Conservative verification inspection (stale or high-uncertainty component).",
                    "stale_assessment": stale,
                    "confidence": rec.get("confidence"),
                    "recommendation_status": rec.get("status"),
                    "cost_assumption_notes": profile.get("notes"),
                    "currency": currency,
                    "extra_inspection": True,
                }
                events.append(extra_event)

        # Conservative: MONITOR components get a single 90-day inspection (base
        # event already added above as inspection).

    return events, beyond_horizon


def aggregate(events, horizons):
    per = {}
    for h in horizons:
        per[h] = {
            "total_estimated_cost": 0.0,
            "expected_inspections": 0,
            "expected_replacements": 0,
            "vehicles_affected": set(),
            "cost_by_component_type": {},
            "cost_by_priority": {},
        }
    for ev in events:
        if ev.get("beyond_horizon"):
            continue
        for h in horizons:
            if ev["expected_within_days"] <= h:
                bucket = per[h]
                bucket["total_estimated_cost"] += ev["estimated_cost"]
                if ev["forecast_event"] == "inspection":
                    bucket["expected_inspections"] += 1
                else:
                    bucket["expected_replacements"] += 1
                bucket["vehicles_affected"].add(ev["vehicle_id"])
                ct = ev.get("component_type")
                bucket["cost_by_component_type"][ct] = (
                    bucket["cost_by_component_type"].get(ct, 0.0) + ev["estimated_cost"])
                pr = ev.get("maintenance_priority")
                bucket["cost_by_priority"][pr] = (
                    bucket["cost_by_priority"].get(pr, 0.0) + ev["estimated_cost"])

    fleet = {}
    for h in horizons:
        b = per[h]
        included = [e for e in events
                    if not e.get("beyond_horizon") and e["expected_within_days"] <= h]
        included_sorted = sorted(included, key=lambda e: e["estimated_cost"], reverse=True)
        top = []
        for e in included_sorted[:5]:
            top.append({
                "vehicle_identifier": e.get("vehicle_identifier"),
                "component_serial_number": e.get("component_serial_number"),
                "component_type": e.get("component_type"),
                "maintenance_priority": e.get("maintenance_priority"),
                "forecast_event": e.get("forecast_event"),
                "estimated_cost": e["estimated_cost"],
                "reason": e["reasoning"],
            })
        fleet[h] = {
            "horizon_days": h,
            "total_estimated_cost": round(b["total_estimated_cost"], 2),
            "expected_inspections": b["expected_inspections"],
            "expected_replacements": b["expected_replacements"],
            "vehicles_affected": len(b["vehicles_affected"]),
            "cost_by_component_type": {
                k: round(v, 2) for k, v in sorted(b["cost_by_component_type"].items())
            },
            "cost_by_priority": {
                k: round(v, 2) for k, v in sorted(b["cost_by_priority"].items())
            },
            "top_contributors": top,
        }
    return fleet, per


def scenario_totals(events, horizons, contingency_percent, scenario):
    fleet, per = aggregate(events, horizons)
    max_h = max(horizons) if horizons else 90
    base = per[max_h]["total_estimated_cost"] if max_h in per else 0.0
    if scenario == "conservative":
        contingency = round(base * contingency_percent, 2)
    else:
        contingency = 0.0
    total = round(base + contingency, 2)
    comparison = {
        "budget_30_day": fleet[horizons[0]]["total_estimated_cost"] if horizons else 0.0,
        "budget_60_day": (fleet[60]["total_estimated_cost"] if 60 in fleet else
                          (fleet[horizons[-1]]["total_estimated_cost"] if horizons else 0.0)),
        "budget_90_day": (fleet[90]["total_estimated_cost"] if 90 in fleet else
                          (fleet[horizons[-1]]["total_estimated_cost"] if horizons else 0.0)),
        "base_estimated_cost": round(base, 2),
        "contingency_amount": contingency,
        "total_estimated_cost": total,
    }
    # Fix budget keys to actual horizons present
    comparison["budget_30_day"] = fleet[30]["total_estimated_cost"] if 30 in fleet else 0.0
    comparison["budget_60_day"] = fleet[60]["total_estimated_cost"] if 60 in fleet else 0.0
    comparison["budget_90_day"] = fleet[90]["total_estimated_cost"] if 90 in fleet else 0.0
    return fleet, comparison
