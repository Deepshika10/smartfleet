"""Deterministic procurement rules.

Pure logic: no FastAPI, no database, no LLM imports.
"""

import math
import re

VALID_STATUSES = ("PENDING_APPROVAL", "APPROVED", "REJECTED", "CANCELLED")
TERMINAL_STATUSES = ("REJECTED", "CANCELLED")
ACTIVE_STATUSES = ("PENDING_APPROVAL", "APPROVED")

TRANSITIONS = {
    "PENDING_APPROVAL": {"APPROVED", "REJECTED", "CANCELLED"},
    "APPROVED": {"CANCELLED"},
    "REJECTED": set(),
    "CANCELLED": set(),
}

DISCLAIMER = (
    "Simulated procurement request only. Not a purchase order, payment, or "
    "external vendor commitment. Verify terms with a qualified procurement officer."
)


def is_actionable_maintenance(rec):
    priority = (rec.get("priority") or "").strip().upper()
    status = (rec.get("status") or "").strip().upper()
    action = (rec.get("recommended_action") or "").lower()
    if status == "COMPLETED":
        return False, "maintenance_completed"
    if status == "CANCELLED":
        return False, "maintenance_cancelled"
    if status not in ("PENDING", "APPROVED"):
        return False, "maintenance_not_actionable"
    if priority == "MONITOR":
        return False, "monitor_only_no_procurement"
    if "no immediate maintenance" in action or "continue routine monitoring" in action:
        return False, "monitor_only_no_procurement"
    if not rec.get("predicted_rul") and not rec.get("failure_probability"):
        return False, "insufficient_data"
    return True, None


def validate_procurement_inputs(quantity, unit_price, currency,
                               estimated_delivery_days, vendor_active,
                               stock_quantity, required_quantity=1):
    reasons = []
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        reasons.append("invalid_quantity")
    price = None
    try:
        price = float(unit_price)
    except (TypeError, ValueError):
        price = None
    if price is None or not math.isfinite(price) or price < 0:
        reasons.append("invalid_unit_price")
    if not isinstance(currency, str) or not currency.strip():
        reasons.append("invalid_currency")
    if not isinstance(estimated_delivery_days, int) or isinstance(estimated_delivery_days, bool) or estimated_delivery_days < 0:
        # allow float-like
        try:
            d = int(estimated_delivery_days)
            if d < 0:
                reasons.append("invalid_delivery_days")
        except (TypeError, ValueError):
            reasons.append("invalid_delivery_days")
    if vendor_active is not True:
        reasons.append("vendor_inactive")
    try:
        stock = int(stock_quantity)
    except (TypeError, ValueError):
        stock = None
    if stock is None or stock < required_quantity:
        reasons.append("insufficient_stock")
    total_ok = True
    if price is not None and isinstance(quantity, int) and not isinstance(quantity, bool) and quantity > 0:
        total = price * quantity
        if not math.isfinite(total) or total < 0:
            total_ok = False
    if not total_ok:
        reasons.append("invalid_total")
    return (len(reasons) == 0), reasons


def transition_allowed(old_status, new_status):
    old = (old_status or "").strip().upper()
    new = (new_status or "").strip().upper()
    if old not in TRANSITIONS:
        return False
    return new in TRANSITIONS[old]


def is_terminal(status):
    return (status or "").strip().upper() in TERMINAL_STATUSES


def is_active(status):
    return (status or "").strip().upper() in ACTIVE_STATUSES


def make_request_id():
    import uuid
    return "PR-" + uuid.uuid4().hex[:12].upper()


def vendor_matches_recommendation(vendor_rec, maintenance_rec):
    if vendor_rec is None or maintenance_rec is None:
        return False
    if vendor_rec.get("recommendation_id") is not None and \
       vendor_rec.get("recommendation_id") != maintenance_rec.get("id"):
        return False
    if vendor_rec.get("vehicle_id") != maintenance_rec.get("vehicle_id"):
        return False
    if vendor_rec.get("component_id") != maintenance_rec.get("component_id"):
        return False
    return True
