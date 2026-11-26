"""Script-style tests for the Health Assessment deterministic rules.

Run: python ml/health/test_health_assessment.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from ml.health.health_rules import classify_health, validate_required_inputs

PASS = 0
FAIL = 0


def check(name, actual, expected):
    global PASS, FAIL
    if actual == expected:
        PASS += 1
        print(f"  PASS: {name} -> {actual}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} -> got {actual}, expected {expected}")


def expect_raises(name, fn):
    global PASS, FAIL
    try:
        fn()
        FAIL += 1
        print(f"  FAIL: {name} -> no error raised")
    except (ValueError, TypeError):
        PASS += 1
        print(f"  PASS: {name} -> raised as expected")


print("HEALTHY case")
r = classify_health(90.0, 0.10, 80.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=100.0)
check("status", r["health_status"], "HEALTHY")
check("confidence", r["confidence"], "HIGH")

print("GOOD case")
r = classify_health(45.0, 0.20, 35.0, digital_twin_status="WARNING",
                    thickness=7.0, temperature=70.0, uncertainty=5.0, upper_bound=55.0)
check("status", r["health_status"], "GOOD")

print("WARNING cases")
r = classify_health(45.0, 0.50, 35.0, digital_twin_status="HEALTHY",
                    thickness=7.0, temperature=70.0, uncertainty=5.0, upper_bound=55.0)
check("prob 0.50", r["health_status"], "WARNING")
r = classify_health(10.0, 0.10, 5.0, digital_twin_status="HEALTHY",
                    thickness=7.0, temperature=70.0, uncertainty=2.0, upper_bound=14.0)
check("rul<=15", r["health_status"], "WARNING")
check("conflict flag", "rul_probability_mismatch:low_rul_low_probability" in r["conflicts"], True)
r = classify_health(25.0, 0.10, 10.0, digital_twin_status="HEALTHY",
                    thickness=7.0, temperature=70.0, uncertainty=5.0, upper_bound=40.0)
check("rul<=30 & lower<15", r["health_status"], "WARNING")

print("CRITICAL cases")
r = classify_health(80.0, 0.95, 70.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=90.0)
check("prob>=0.90", r["health_status"], "CRITICAL")
check("twin mismatch", "twin_probability_mismatch:healthy_twin_critical_risk" in r["conflicts"], True)
r = classify_health(5.0, 0.75, 2.0, digital_twin_status="WARNING",
                    thickness=5.0, temperature=70.0, uncertainty=2.0, upper_bound=8.0)
check("rul<=7 & p>=0.70", r["health_status"], "CRITICAL")

print("Boundaries")
r = classify_health(61.0, 0.39, 55.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=67.0)
check("healthy boundary", r["health_status"], "HEALTHY")
r = classify_health(60.0, 0.39, 55.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=65.0)
check("rul=60 -> GOOD", r["health_status"], "GOOD")
r = classify_health(80.0, 0.40, 70.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=90.0)
check("prob=0.40 -> WARNING", r["health_status"], "WARNING")

print("High uncertainty caps HEALTHY")
r = classify_health(90.0, 0.10, 30.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=50.0, upper_bound=150.0)
check("status capped", r["health_status"], "GOOD")
check("confidence LOW", r["confidence"], "LOW")

print("Sensor escalation")
r = classify_health(90.0, 0.10, 80.0, digital_twin_status="HEALTHY",
                    thickness=3.0, temperature=60.0, uncertainty=5.0, upper_bound=100.0)
check("thin pad escalates", r["health_status"], "GOOD")
r = classify_health(45.0, 0.20, 35.0, digital_twin_status="WARNING",
                    thickness=7.0, temperature=110.0, uncertainty=5.0, upper_bound=55.0)
check("hot escalates", r["health_status"], "WARNING")

print("High prob + high RUL trusts probability")
r = classify_health(90.0, 0.75, 80.0, digital_twin_status="HEALTHY",
                    thickness=8.0, temperature=60.0, uncertainty=5.0, upper_bound=100.0)
check("min WARNING", r["health_status"], "WARNING")
check("conflict", "high_probability_high_rul:trust_probability" in r["conflicts"], True)

print("Invalid inputs")
expect_raises("missing rul", lambda: classify_health(None, 0.1, 5.0))
expect_raises("NaN prob", lambda: classify_health(50.0, float("nan"), 40.0))
expect_raises("inf rul", lambda: classify_health(float("inf"), 0.1, 40.0))
gaps = validate_required_inputs(None, 1.0, 1.0, 2.0, 0.5)
check("gaps detect None", len(gaps) > 0, True)
gaps = validate_required_inputs(10.0, 1.0, 8.0, 12.0, 1.5)
check("prob>1 flagged", "out_of_range:failure_probability" in gaps, True)
r = classify_health(90.0, 0.10, 80.0, digital_twin_status="HEALTHY",
                    thickness=None, temperature=None, uncertainty=5.0, upper_bound=100.0)
check("missing sensors no crash", r["health_status"], "HEALTHY")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
