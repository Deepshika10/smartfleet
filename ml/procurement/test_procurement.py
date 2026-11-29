"""Unit tests for procurement rules.

Run: venv/bin/python ml/procurement/test_procurement.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from ml.procurement.procurement_rules import (
    DISCLAIMER, TRANSITIONS, is_actionable_maintenance,
    is_active, is_terminal, make_request_id, transition_allowed,
    validate_procurement_inputs, vendor_matches_recommendation,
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


print("Actionability")
check("PENDING actionable", is_actionable_maintenance({"priority": "HIGH", "status": "PENDING", "recommended_action": "Schedule replacement", "predicted_rul": 10.0})[0] is True)
check("APPROVED actionable", is_actionable_maintenance({"priority": "MEDIUM", "status": "APPROVED", "recommended_action": "Inspect", "predicted_rul": 20.0})[0] is True)
check("COMPLETED skipped", is_actionable_maintenance({"priority": "HIGH", "status": "COMPLETED", "recommended_action": "x", "predicted_rul": 10.0})[1] == "maintenance_completed")
check("CANCELLED skipped", is_actionable_maintenance({"priority": "HIGH", "status": "CANCELLED", "recommended_action": "x", "predicted_rul": 10.0})[1] == "maintenance_cancelled")
check("MONITOR skipped", is_actionable_maintenance({"priority": "MONITOR", "status": "PENDING", "recommended_action": "Continue routine monitoring.", "predicted_rul": 60.0})[1] == "monitor_only_no_procurement")
check("no-action wording skipped", is_actionable_maintenance({"priority": "LOW", "status": "PENDING", "recommended_action": "No immediate maintenance.", "predicted_rul": 40.0})[1] == "monitor_only_no_procurement")
check("insufficient data skipped", is_actionable_maintenance({"priority": "HIGH", "status": "PENDING", "recommended_action": "Schedule replacement"})[1] == "insufficient_data")

print("Validation")
ok, reasons = validate_procurement_inputs(1, 100.0, "INR", 3, True, 5, 1)
check("valid inputs", ok and reasons == [])
ok, reasons = validate_procurement_inputs(0, 100.0, "INR", 3, True, 5, 1)
check("invalid quantity", "invalid_quantity" in reasons)
ok, reasons = validate_procurement_inputs(1, -5.0, "INR", 3, True, 5, 1)
check("invalid price", "invalid_unit_price" in reasons)
ok, reasons = validate_procurement_inputs(1, 100.0, "", 3, True, 5, 1)
check("invalid currency", "invalid_currency" in reasons)
ok, reasons = validate_procurement_inputs(1, 100.0, "INR", -1, True, 5, 1)
check("invalid delivery", "invalid_delivery_days" in reasons)
ok, reasons = validate_procurement_inputs(1, 100.0, "INR", 3, False, 5, 1)
check("inactive vendor", "vendor_inactive" in reasons)
ok, reasons = validate_procurement_inputs(1, 100.0, "INR", 3, True, 0, 1)
check("insufficient stock", "insufficient_stock" in reasons)
ok, reasons = validate_procurement_inputs(True, 100.0, "INR", 3, True, 5, 1)
check("bool quantity rejected", "invalid_quantity" in reasons)

print("Transitions")
check("PENDING->APPROVED allowed", transition_allowed("PENDING_APPROVAL", "APPROVED"))
check("PENDING->REJECTED allowed", transition_allowed("PENDING_APPROVAL", "REJECTED"))
check("PENDING->CANCELLED allowed", transition_allowed("PENDING_APPROVAL", "CANCELLED"))
check("APPROVED->CANCELLED allowed", transition_allowed("APPROVED", "CANCELLED"))
check("APPROVED->REJECTED forbidden", not transition_allowed("APPROVED", "REJECTED"))
check("REJECTED->APPROVED forbidden", not transition_allowed("REJECTED", "APPROVED"))
check("CANCELLED->APPROVED forbidden", not transition_allowed("CANCELLED", "APPROVED"))
check("terminal REJECTED", is_terminal("REJECTED"))
check("terminal CANCELLED", is_terminal("CANCELLED"))
check("active PENDING", is_active("PENDING_APPROVAL"))
check("active APPROVED", is_active("APPROVED"))

print("Request ID")
rid = make_request_id()
check("request id format PR-XXXXXXXXXXXX", rid.startswith("PR-") and len(rid) == 15)

print("Vendor/recommendation matching")
check("matching ids", vendor_matches_recommendation(
    {"recommendation_id": 5, "vehicle_id": 1, "component_id": 2},
    {"id": 5, "vehicle_id": 1, "component_id": 2}) is True)
check("mismatched recommendation id", vendor_matches_recommendation(
    {"recommendation_id": 6, "vehicle_id": 1, "component_id": 2},
    {"id": 5, "vehicle_id": 1, "component_id": 2}) is False)
check("mismatched vehicle", vendor_matches_recommendation(
    {"recommendation_id": 5, "vehicle_id": 2, "component_id": 2},
    {"id": 5, "vehicle_id": 1, "component_id": 2}) is False)
check("mismatched component", vendor_matches_recommendation(
    {"recommendation_id": 5, "vehicle_id": 1, "component_id": 3},
    {"id": 5, "vehicle_id": 1, "component_id": 2}) is False)

print("Disclaimer")
check("disclaimer non-empty", bool(DISCLAIMER) and "purchase order" in DISCLAIMER)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
