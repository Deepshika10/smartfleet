"""Deterministic vendor scoring, eligibility and ranking logic.

Pure logic: no FastAPI, no database, no LLM imports. All inputs are plain
dicts; missing/invalid values are never treated as favorable.
"""

import math

CURRENCY = "INR"

WEIGHTS = {
    "URGENT": {"price": 0.15, "availability": 0.30, "delivery": 0.30,
               "rating": 0.15, "warranty": 0.10},
    "HIGH":   {"price": 0.20, "availability": 0.25, "delivery": 0.25,
               "rating": 0.20, "warranty": 0.10},
    "MEDIUM": {"price": 0.30, "availability": 0.20, "delivery": 0.15,
               "rating": 0.25, "warranty": 0.10},
    "LOW":    {"price": 0.35, "availability": 0.10, "delivery": 0.10,
               "rating": 0.25, "warranty": 0.20},
    "MONITOR":{"price": 0.30, "availability": 0.10, "delivery": 0.10,
               "rating": 0.30, "warranty": 0.20},
}

REQUIRED_QUANTITY = 1


def _finite_number(value, lo=None, hi=None):
    if value is None or isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(n):
        return None
    if lo is not None and n < lo:
        return None
    if hi is not None and n > hi:
        return None
    return n


def _norm_text(value):
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text if text else None


def is_eligible(vendor, component_type, required_quantity=REQUIRED_QUANTITY):
    """Return (eligible: bool, reason: str or None)."""
    if not isinstance(vendor, dict):
        return False, "invalid_vendor_record"
    if vendor.get("active") is not True:
        return False, "inactive_vendor"
    vtype = _norm_text(vendor.get("component_type"))
    if vtype is None or vtype != (component_type or "").strip():
        return False, "component_type_mismatch"
    price = _finite_number(vendor.get("price"), 0.0)
    stock = _finite_number(vendor.get("stock_quantity"), 0.0)
    lead = _finite_number(vendor.get("lead_time_days"), 0.0)
    rating = _finite_number(vendor.get("rating"), 0.0, 5.0)
    warranty = _finite_number(vendor.get("warranty_months"), 0.0)
    if price is None:
        return False, "invalid_price"
    if stock is None:
        return False, "invalid_stock"
    if lead is None:
        return False, "invalid_lead_time"
    if rating is None:
        return False, "invalid_rating"
    if warranty is None:
        return False, "invalid_warranty"
    if stock < required_quantity:
        return False, "insufficient_stock"
    return True, None


def normalize_scores(eligible_vendors):
    """Return list of dicts with normalized scores per vendor.

    Each entry: {vendor, price_score, availability_score, delivery_score,
    rating_score, warranty_score, minmax metadata}. Empty list if none.
    """
    if not eligible_vendors:
        return []
    prices = [float(v["price"]) for v in eligible_vendors]
    leads = [float(v["lead_time_days"]) for v in eligible_vendors]
    stocks = [float(v["stock_quantity"]) for v in eligible_vendors]
    warranties = [float(v["warranty_months"]) for v in eligible_vendors]
    required = 1
    # min/max
    p_min, p_max = min(prices), max(prices)
    l_min, l_max = min(leads), max(leads)
    w_min, w_max = min(warranties), max(warranties)

    out = []
    for v in eligible_vendors:
        price = float(v["price"])
        lead = float(v["lead_time_days"])
        stock = float(v["stock_quantity"])
        rating = float(v["rating"])
        warranty = float(v["warranty_months"])
        if p_max == p_min:
            price_score = 1.0
        else:
            price_score = (p_max - price) / (p_max - p_min)
        availability_score = min(stock / required, 1.0) if required > 0 else 0.0
        if l_max == l_min:
            delivery_score = 1.0
        else:
            delivery_score = (l_max - lead) / (l_max - l_min)
        rating_score = rating / 5.0
        if w_max == w_min:
            warranty_score = 1.0
        else:
            warranty_score = (warranty - w_min) / (w_max - w_min)
        # clamp
        for s in (price_score, availability_score, delivery_score, rating_score, warranty_score):
            pass
        price_score = max(0.0, min(1.0, price_score))
        availability_score = max(0.0, min(1.0, availability_score))
        delivery_score = max(0.0, min(1.0, delivery_score))
        rating_score = max(0.0, min(1.0, rating_score))
        warranty_score = max(0.0, min(1.0, warranty_score))
        out.append({
            "vendor": v,
            "price_score": round(price_score, 6),
            "availability_score": round(availability_score, 6),
            "delivery_score": round(delivery_score, 6),
            "rating_score": round(rating_score, 6),
            "warranty_score": round(warranty_score, 6),
        })
    return out


def score_vendor(normalized, weights):
    """Return (score, breakdown dict) for one normalized vendor."""
    w = weights
    components = {
        "price": normalized["price_score"] * w["price"],
        "availability": normalized["availability_score"] * w["availability"],
        "delivery": normalized["delivery_score"] * w["delivery"],
        "rating": normalized["rating_score"] * w["rating"],
        "warranty": normalized["warranty_score"] * w["warranty"],
    }
    score = sum(components.values())
    breakdown = {
        "weights": dict(w),
        "normalized_scores": {
            "price": normalized["price_score"],
            "availability": normalized["availability_score"],
            "delivery": normalized["delivery_score"],
            "rating": normalized["rating_score"],
            "warranty": normalized["warranty_score"],
        },
        "weighted_contributions": {k: round(v, 6) for k, v in components.items()},
    }
    return round(score, 6), breakdown


def weights_for_priority(priority):
    p = (priority or "").strip().upper()
    return WEIGHTS.get(p, WEIGHTS["MEDIUM"])


def eligibility_issues(vendors, component_type, required_quantity=REQUIRED_QUANTITY):
    """Return (eligible_list, issues_list)."""
    eligible = []
    issues = []
    for v in vendors or []:
        ok, reason = is_eligible(v, component_type, required_quantity)
        if ok:
            eligible.append(v)
        else:
            vid = v.get("vendor_id") if isinstance(v, dict) else None
            issues.append({"vendor_id": vid, "reason": reason})
    return eligible, issues


def optimize_component(component_type, vendors_for_type, priority,
                      required_quantity=REQUIRED_QUANTITY):
    """Score/rank vendors for a single component type.

    vendors_for_type: list of vendor dicts (already for this component_type).
    Returns (ranked_list, issues_list).
    """
    eligible, issues = eligibility_issues(vendors_for_type, component_type,
                                          required_quantity)
    normalized = normalize_scores(eligible)
    weights = weights_for_priority(priority)
    scored = []
    for norm in normalized:
        score, breakdown = score_vendor(norm, weights)
        v = norm["vendor"]
        scored.append({
            "vendor": v,
            "vendor_id": v.get("vendor_id"),
            "vendor_name": v.get("vendor_name"),
            "score": score,
            "score_breakdown": breakdown,
            "price": v.get("price"),
            "stock_quantity": v.get("stock_quantity"),
            "lead_time_days": v.get("lead_time_days"),
            "rating": v.get("rating"),
            "warranty_months": v.get("warranty_months"),
        })
    # deterministic tie-break
    scored.sort(key=lambda x: (
        -x["score"],
        x["price"] if x["price"] is not None else float("inf"),
        x["lead_time_days"] if x["lead_time_days"] is not None else float("inf"),
        -(x["rating"] if x["rating"] is not None else 0.0),
        str(x["vendor_id"] or ""),
    ))
    for idx, item in enumerate(scored, start=1):
        item["rank"] = idx
    return scored, issues


def is_actionable_recommendation(rec):
    """Only recommendations that genuinely need a part/service."""
    priority = (rec.get("priority") or "").strip().upper()
    status = (rec.get("status") or "").strip().upper()
    action = (rec.get("recommended_action") or "").lower()
    if status not in ("PENDING", "APPROVED"):
        return False, f"recommendation_{status.lower()}"
    if priority == "MONITOR":
        return False, "monitor_only_no_vendor_needed"
    # Insufficient data: skip
    if not rec.get("predicted_rul") and not rec.get("failure_probability"):
        # allow if priority is actionable anyway? require at least one signal
        if priority not in ("URGENT", "HIGH", "MEDIUM", "LOW"):
            return False, "insufficient_data"
    # If recommended_action explicitly says no maintenance, skip
    if "no immediate maintenance" in action or "continue routine monitoring" in action:
        return False, "monitor_only_no_vendor_needed"
    return True, None
