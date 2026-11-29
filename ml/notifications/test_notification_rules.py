"""Unit tests for notification rules.

Run: venv/bin/python ml/notifications/test_notification_rules.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from ml.notifications.notification_rules import (
    COST_INCREASE_PERCENT, COST_THRESHOLD_DEFAULT, INSUFFICIENT_READINGS_THRESHOLD,
    SEVERITY_ORDER, STALE_ASSESSMENT_SECONDS, STALE_TELEMETRY_SECONDS,
    TRANSITIONS, VERY_STALE_TELEMETRY_SECONDS,
    base_key, cost_severity, data_severity, health_severity,
    higher_severity, is_terminal, maintenance_severity, procurement_severity,
    severity_rank, transition_allowed, vendor_severity,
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


print("Severity ordering")
for a, b in (("CRITICAL", "HIGH"), ("HIGH", "MEDIUM"), ("MEDIUM", "LOW"), ("LOW", "INFO")):
    check(f"{a} > {b}", severity_rank(a) > severity_rank(b))
check("higher_severity picks max", higher_severity("LOW", "HIGH") == "HIGH")

print("Transitions")
check("UNREAD->READ allowed", transition_allowed("UNREAD", "READ"))
check("UNREAD->ACKNOWLEDGED allowed", transition_allowed("UNREAD", "ACKNOWLEDGED"))
check("UNREAD->RESOLVED allowed", transition_allowed("UNREAD", "RESOLVED"))
check("READ->ACKNOWLEDGED allowed", transition_allowed("READ", "ACKNOWLEDGED"))
check("READ->RESOLVED allowed", transition_allowed("READ", "RESOLVED"))
check("ACKNOWLEDGED->RESOLVED allowed", transition_allowed("ACKNOWLEDGED", "RESOLVED"))
check("RESOLVED terminal", is_terminal("RESOLVED"))
check("RESOLVED->READ forbidden", not transition_allowed("RESOLVED", "READ"))
check("READ->UNREAD forbidden", not transition_allowed("READ", "UNREAD"))

print("Health severity")
check("CRITICAL status -> CRITICAL", health_severity("CRITICAL", 0.1) == "CRITICAL")
check("WARNING -> HIGH", health_severity("WARNING", 0.1) == "HIGH")
check("p>=0.9 -> CRITICAL", health_severity("GOOD", 0.95) == "CRITICAL")
check("p>=0.7 -> HIGH", health_severity("GOOD", 0.75) == "HIGH")
check("p>=0.4 -> MEDIUM", health_severity("GOOD", 0.45) == "MEDIUM")
check("sensor escalation -> HIGH", health_severity("GOOD", 0.1, sensor_escalation=True) == "HIGH")
check("high uncertainty -> MEDIUM", health_severity("HEALTHY", 0.1, high_uncertainty=True) == "MEDIUM")
check("data gaps -> MEDIUM", health_severity("HEALTHY", 0.1, has_gaps=True) == "MEDIUM")

print("Maintenance severity")
check("URGENT -> CRITICAL", maintenance_severity("URGENT", 60) == "CRITICAL")
check("HIGH -> HIGH", maintenance_severity("HIGH", 60) == "HIGH")
check("RUL<=0 -> CRITICAL", maintenance_severity("LOW", 0) == "CRITICAL")
check("RUL<=7 -> CRITICAL", maintenance_severity("LOW", 5) == "CRITICAL")
check("RUL<=15 -> HIGH", maintenance_severity("LOW", 10) == "HIGH")

print("Data/vendor/procurement/cost severity")
check("no assessment -> HIGH", data_severity("no_health_assessment") == "HIGH")
check("insufficient readings -> HIGH", data_severity("insufficient_data") == "HIGH")
check("stale telemetry very stale -> HIGH", data_severity("stale_telemetry", age_seconds=4000) == "HIGH")
check("stale telemetry -> MEDIUM", data_severity("stale_telemetry", age_seconds=400) == "MEDIUM")
check("no eligible vendor -> HIGH", vendor_severity("no_eligible_vendor") == "HIGH")
check("procurement rejected -> HIGH", procurement_severity("REJECTED") == "HIGH")
check("procurement pending -> MEDIUM", procurement_severity("PENDING_APPROVAL") == "MEDIUM")
check("cost increase -> MEDIUM", cost_severity(increase_percent=0.25) == "MEDIUM")
check("cost below threshold -> INFO", cost_severity(total=50000.0) == "INFO")
check("cost zero baseline no increase alert", cost_severity(increase_percent=None, total=5000.0) == "INFO")

print("base_key")
check("base_key format", base_key("HEALTH", 1, 2, "health_risk") == "HEALTH:1:2:health_risk")
check("fleet base key", base_key("COST", None, None, "cost_alert") == "COST:fleet:all:cost_alert")

print("Constants")
check("thresholds present", INSUFFICIENT_READINGS_THRESHOLD == 20 and STALE_ASSESSMENT_SECONDS == 600)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
