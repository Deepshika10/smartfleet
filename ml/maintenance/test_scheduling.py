"""Unit tests for deterministic maintenance scheduling rules.

Run: venv/bin/python ml/maintenance/test_scheduling.py
"""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from ml.maintenance.scheduling_rules import (
    ACTIONS,
    PRIORITY_ORDER,
    assess_staleness,
    evaluate_assessment,
    rank_recommendations,
)

PASS = 0
FAIL = 0
NOW = datetime(2026, 11, 26, 12, 0, 0)


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {name} {extra}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {extra}")


def ev(**overrides):
    base = dict(
        health_status="GOOD", failure_probability=0.10, predicted_rul=45.0,
        lower_bound=35.0, uncertainty=3.0, upper_bound=55.0, confidence="HIGH",
        risk_level="LOW", digital_twin_health_score=80.0,
        digital_twin_status="HEALTHY", data_gaps_raw="[]", conflict_flags_raw="[]",
        created_at=NOW - timedelta(seconds=10), now=NOW,
        latest_reading_timestamp=NOW - timedelta(seconds=5),
    )
    base.update(overrides)
    return evaluate_assessment(**base)


print("Priority bands")
check("HEALTHY clean -> MONITOR", ev(health_status="HEALTHY", digital_twin_status="HEALTHY")["priority"] == "MONITOR")
check("GOOD -> LOW", ev()["priority"] == "LOW")
check("WARNING -> MEDIUM", ev(health_status="WARNING", failure_probability=0.5, risk_level="MEDIUM")["priority"] == "MEDIUM")
check("CRITICAL -> URGENT", ev(health_status="CRITICAL", failure_probability=0.95, risk_level="CRITICAL")["priority"] == "URGENT")

print("Required regression: GOOD + p=0.75 -> HIGH (quantitative override)")
r = ev(health_status="GOOD", failure_probability=0.75, risk_level="HIGH")
check("GOOD+p0.75 priority", r["priority"] == "HIGH", r["priority"])
check("GOOD+p0.75 not LOW", r["priority"] != "LOW")

print("Threshold boundaries")
for p, expected in ((0.8999, "HIGH"), (0.90, "URGENT"), (0.6999, "MEDIUM"), (0.70, "HIGH"), (0.3999, "LOW"), (0.40, "MEDIUM")):
    got = ev(health_status="GOOD", failure_probability=p,
             risk_level="LOW" if p < 0.4 else "MEDIUM")["priority"]
    check(f"p={p} -> {expected}", got == expected, got)
for rul, lower, expected in ((7.0, 7.0, "URGENT"), (7.1, 7.1, "HIGH"),
                             (15.0, 15.0, "HIGH"), (15.1, 15.1, "LOW"),
                             (30.0, 10.0, "HIGH"), (30.0, 20.0, "LOW")):
    got = ev(health_status="GOOD", predicted_rul=rul, lower_bound=lower,
             upper_bound=lower + 3.0, failure_probability=0.1)["priority"]
    check(f"rul={rul} lower={lower} -> {expected}", got == expected, got)

print("Conflict handling")
r = ev(health_status="WARNING", predicted_rul=10.0, failure_probability=0.10)
check("low RUL + low p -> HIGH", r["priority"] == "HIGH")
r = ev(health_status="GOOD", failure_probability=0.75, predicted_rul=90.0, risk_level="HIGH")
check("high p + high RUL -> HIGH", r["priority"] == "HIGH")
r = ev(health_status="CRITICAL", failure_probability=0.95,
       digital_twin_status="HEALTHY", risk_level="CRITICAL")
check("twin HEALTHY + p CRITICAL -> URGENT", r["priority"] == "URGENT")

print("High uncertainty never improves priority")
r = ev(health_status="HEALTHY", uncertainty=50.0, upper_bound=150.0,
       digital_twin_status="HEALTHY")
check("high uncertainty forbids MONITOR", r["priority"] != "MONITOR", r["priority"])
check("high uncertainty confidence <= MEDIUM", r["confidence"] in ("MEDIUM", "LOW"))

print("Sensor escalation (from persisted conflict flags)")
r = ev(conflict_flags_raw='["sensor_escalation:thickness_mm=3.2<=3.5"]',
       health_status="GOOD")
check("sensor escalation -> URGENT", r["priority"] == "URGENT")
check("threshold labelled project-configured",
      any("project-configured" in e for e in r["evidence"]))

print("Robustness: null / malformed / unexpected")
r = ev(health_status="CRITICAL", failure_probability=None, predicted_rul=None)
check("CRITICAL with null numerics stays URGENT", r["priority"] == "URGENT")
r = ev(health_status="HEALTHY", failure_probability=float("nan"),
       predicted_rul=float("inf"))
check("NaN/Inf are not zero and not healthy", r["priority"] != "MONITOR")
check("invalid flags recorded", any(f.startswith("invalid:") for f in r["flags"]))
r = ev(health_status="BROKEN", failure_probability=0.75, risk_level="HIGH")
check("unexpected health still HIGH by p", r["priority"] == "HIGH")
check("unexpected status flagged", "unexpected_health_status" in r["flags"])
r = ev(health_status="HEALTHY", data_gaps_raw="{not json",
       conflict_flags_raw="also bad")
check("malformed JSON flagged", "unparseable_metadata" in r["flags"])
check("malformed metadata forbids MONITOR", r["priority"] != "MONITOR")
r = ev(health_status=None, failure_probability=None, predicted_rul=None,
       lower_bound=None, uncertainty=None, upper_bound=None,
       digital_twin_health_score=None)
check("no signals -> insufficient", r.get("insufficient") is True)
r = ev(health_status=None, failure_probability=0.1, predicted_rul=100.0)
check("missing label + healthy numbers -> LOW, never MONITOR", r["priority"] == "LOW")

print("Staleness")
stale, reason, age = assess_staleness(NOW - timedelta(seconds=601), NOW,
                                      NOW - timedelta(seconds=5))
check("age > 600s -> stale", stale and "age_exceeded" in (reason or ""))
stale, reason, _ = assess_staleness(NOW - timedelta(seconds=30), NOW,
                                    NOW - timedelta(seconds=5))
check("slightly newer reading is NOT stale", not stale)
stale, reason, _ = assess_staleness(NOW - timedelta(seconds=100), NOW,
                                    NOW + timedelta(seconds=200))
check("newer data beyond grace -> stale", stale and "newer_data_beyond_grace" in reason)
stale, _, _ = assess_staleness(NOW - timedelta(seconds=10), NOW,
                               NOW + timedelta(seconds=60))
check("newer data within grace -> NOT stale", not stale)
r = ev(health_status="CRITICAL", failure_probability=0.95,
       risk_level="CRITICAL", created_at=NOW - timedelta(seconds=3600))
check("stale CRITICAL stays URGENT", r["priority"] == "URGENT")
check("stale flagged", r["stale_assessment"] is True)
check("stale caps confidence at MEDIUM", r["confidence"] != "HIGH")

print("Safety wording")
for band, action in ACTIONS.items():
    check(f"{band} action has no definitive failure claim",
          "will fail" not in action.lower() and "authorized" not in action.lower())
check("URGENT mentions qualified personnel and restricts operation",
      "qualified personnel" in ACTIONS["URGENT"] and "Restrict" in ACTIONS["URGENT"])

print("Ranking")
items = [
    {"priority_rank": 3, "failure_probability": 0.1, "predicted_rul": 50.0,
     "digital_twin_health_score": 80.0, "created_at": NOW, "vehicle_id": "B", "component_id": 2},
    {"priority_rank": 0, "failure_probability": 0.95, "predicted_rul": 5.0,
     "digital_twin_health_score": 40.0, "created_at": NOW, "vehicle_id": "A", "component_id": 1},
    {"priority_rank": 0, "failure_probability": 0.95, "predicted_rul": 5.0,
     "digital_twin_health_score": 40.0, "created_at": NOW, "vehicle_id": "A", "component_id": 3},
    {"priority_rank": 1, "failure_probability": None, "predicted_rul": None,
     "digital_twin_health_score": None, "created_at": NOW, "vehicle_id": "C", "component_id": 1},
    {"priority_rank": 1, "failure_probability": 0.2, "predicted_rul": 40.0,
     "digital_twin_health_score": 70.0, "created_at": NOW + timedelta(seconds=1),
     "vehicle_id": "C", "component_id": 2},
]
ordered = rank_recommendations(items)
check("URGENT first", [i["priority_rank"] for i in ordered[:2]] == [0, 0])
check("component ID breaks final tie", ordered[0]["component_id"] == 1 and ordered[1]["component_id"] == 3)
band1 = [i for i in ordered if i["priority_rank"] == 1]
check("null p sorted last within band", band1[-1]["failure_probability"] is None)
check("deterministic across shuffles", [i["component_id"] for i in rank_recommendations(list(reversed(items)))] ==
      [i["component_id"] for i in ordered])

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
