"""Unit tests for deterministic cost forecasting rules.

Run: venv/bin/python ml/cost/test_cost_forecast.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from ml.cost.cost_forecast_rules import (
    HORIZONS, SCENARIOS, aggregate, build_events, cost_for_event,
    expected_maintenance_days, get_cost_profile, is_high_uncertainty,
    scenario_totals, event_type_for_priority,
)

PASS = 0
FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {name} {extra}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {extra}")


ASSUMPTIONS = {
    "currency": "USD",
    "contingency_percent": 0.15,
    "components": {
        "Brake Pad": {
            "replacement_part_cost": 100.0,
            "labor_cost": 50.0,
            "inspection_cost": 20.0,
            "additional_service_cost": 10.0,
        }
    },
    "default_component": {"replacement_part_cost": 0.0, "labor_cost": 0.0,
                          "inspection_cost": 0.0, "additional_service_cost": 0.0},
}

REC = {
    "vehicle_id": 1, "vehicle_identifier": "V1", "component_id": 10,
    "component_serial_number": "BRK-1", "component_type": "Brake Pad",
    "health_status": "CRITICAL", "predicted_rul": 5.0, "failure_probability": 0.95,
    "risk_level": "CRITICAL", "uncertainty": 2.0, "lower_bound": 1.0,
    "upper_bound": 9.0, "digital_twin_health_score": 30.0,
    "digital_twin_status": "CRITICAL", "maintenance_priority": "URGENT",
    "maintenance_window": "IMMEDIATE", "window_upper_days": 1,
    "confidence": "HIGH", "stale_assessment": False, "status": "PENDING",
}


def make_rec(**overrides):
    r = dict(REC)
    r.update(overrides)
    return r


print("Expected-day derivation")
check("min(RUL, window)", expected_maintenance_days(5.0, 1) == 1)
check("RUL only", expected_maintenance_days(40.0, None) == 40)
check("window only", expected_maintenance_days(None, 7) == 7)
check("missing both -> None", expected_maintenance_days(None, None) is None)
check("cap at 90", expected_maintenance_days(200.0, None) == 90)

print("Cost arithmetic")
prof = ASSUMPTIONS["components"]["Brake Pad"]
check("replacement = part+labor+additional", cost_for_event(prof, "replacement") == 160.0)
check("inspection = inspection_cost", cost_for_event(prof, "inspection") == 20.0)
check("event type URGENT -> replacement", event_type_for_priority("URGENT") == "replacement")
check("event type LOW -> inspection", event_type_for_priority("LOW") == "inspection")

print("High uncertainty")
check("high unc detected", is_high_uncertainty(10.0, 5.0, 1.0, 9.0) is True)
check("low unc not flagged", is_high_uncertainty(1.0, 5.0, 4.0, 6.0) is False)
check("missing rul -> False", is_high_uncertainty(1.0, None, 1.0, 2.0) is False)

print("Horizon allocation + consistency")
events, beyond = build_events([make_rec()], ASSUMPTIONS, "expected", (30, 60, 90))
check("one event", len(events) == 1)
check("event horizons include 30/60/90", events[0]["horizons"] == [30, 60, 90])
check("expected_within_days 1", events[0]["expected_within_days"] == 1)
fleet, comp = scenario_totals(events, (30, 60, 90), 0.15, "expected")
check("30<=60<=90", fleet[30]["total_estimated_cost"] <= fleet[60]["total_estimated_cost"] <= fleet[90]["total_estimated_cost"])
check("contingency 0 for expected", comp["contingency_amount"] == 0.0)
check("total == base for expected", comp["total_estimated_cost"] == comp["base_estimated_cost"])

print("Optimistic = URGENT only")
ev_opt, _ = build_events([make_rec(maintenance_priority="LOW")], ASSUMPTIONS, "optimistic", (30, 60, 90))
check("non-urgent excluded in optimistic", len(ev_opt) == 0)
ev_opt2, _ = build_events([make_rec()], ASSUMPTIONS, "optimistic", (30, 60, 90))
check("urgent included in optimistic", len(ev_opt2) == 1)

print("Conservative extras (dedup)")
recs = [
    make_rec(vehicle_id=1, component_id=1, maintenance_priority="URGENT",
             predicted_rul=5.0, uncertainty=10.0, upper_bound=9.0, lower_bound=1.0,
             stale_assessment=True),
]
ev_c, _ = build_events(recs, ASSUMPTIONS, "conservative", (30, 60, 90))
extra = [e for e in ev_c if e.get("extra_inspection")]
check("one extra inspection added", len(extra) == 1)
# same component qualifying via multiple reasons -> still one extra
recs2 = [make_rec(vehicle_id=1, component_id=1, maintenance_priority="URGENT",
                   predicted_rul=5.0, uncertainty=10.0, upper_bound=9.0, lower_bound=1.0,
                   stale_assessment=True)]
ev_c2, _ = build_events(recs2, ASSUMPTIONS, "conservative", (30, 60, 90))
extra2 = [e for e in ev_c2 if e.get("extra_inspection")]
check("dedup: still one extra", len(extra2) == 1)
check("base replacement still present", any(e["forecast_event"] == "replacement" for e in ev_c2))
# MONITOR in conservative gets an inspection
ev_m, _ = build_events([make_rec(maintenance_priority="MONITOR", predicted_rul=40.0,
                                 health_status="HEALTHY", failure_probability=0.05,
                                 risk_level="LOW", maintenance_window="NO_ACTION",
                                 window_upper_days=None)],
                       ASSUMPTIONS, "conservative", (30, 60, 90))
check("MONITOR gets inspection in conservative",
      any(e["forecast_event"] == "inspection" for e in ev_m))

print("Conservative contingency reported separately")
fleet, comp = scenario_totals(ev_c, (30, 60, 90), 0.15, "conservative")
check("contingency > 0", comp["contingency_amount"] > 0)
check("total = base + contingency", abs(comp["total_estimated_cost"] - (comp["base_estimated_cost"] + comp["contingency_amount"])) < 1e-6)
# non-conservative contingency zero
fleet2, comp2 = scenario_totals(ev_c, (30, 60, 90), 0.15, "expected")
check("expected contingency 0", comp2["contingency_amount"] == 0.0)

print("Duplicate recommendation prevention (latest per component)")
rec_a = make_rec(vehicle_id=1, component_id=5, predicted_rul=10.0, maintenance_priority="HIGH")
rec_b = make_rec(vehicle_id=1, component_id=5, predicted_rul=40.0, maintenance_priority="LOW")
# service dedups; rules just process list. Test that aggregation doesn't double count same component if filtered.
# Here simulate by passing only latest (rec_b) -> one event
ev_one, _ = build_events([rec_b], ASSUMPTIONS, "expected", (30, 60, 90))
check("single latest rec -> one event", len(ev_one) == 1)

print("Beyond horizon")
ev_b, beyond = build_events([make_rec(predicted_rul=200.0, maintenance_priority="LOW",
                                      maintenance_window="NEXT_SERVICE", window_upper_days=None)],
                            ASSUMPTIONS, "expected", (30, 60, 90))
check("expected_days capped 90", ev_b[0]["expected_within_days"] == 90)
check("included in 90 horizon", 90 in ev_b[0]["horizons"])

print("Missing RUL fallback")
ev_m2, _ = build_events([make_rec(predicted_rul=None, maintenance_priority="HIGH",
                                  maintenance_window="WITHIN_24_HOURS", window_upper_days=1)],
                        ASSUMPTIONS, "expected", (30, 60, 90))
check("missing RUL uses window", ev_m2[0]["expected_within_days"] == 1)
check("missing_rul in reasoning", "RUL missing" in ev_m2[0]["reasoning"])

print("Top contributors ordering")
fleet3, _ = scenario_totals(ev_c, (30, 60, 90), 0.15, "conservative")
top = fleet3[90]["top_contributors"]
check("top contributors sorted desc", all(top[i]["estimated_cost"] >= top[i+1]["estimated_cost"] for i in range(len(top)-1)))

print("Null handling: no zero coercion of None RUL")
check("None RUL -> fallback not 0", ev_m2[0]["predicted_rul_days"] is None)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
