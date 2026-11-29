"""Unit tests for vendor scoring, eligibility and ranking.

Run: venv/bin/python ml/vendor/test_vendor_scoring.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from ml.vendor.vendor_scoring import (
    CURRENCY, WEIGHTS, eligibility_issues, is_actionable_recommendation,
    is_eligible, normalize_scores, optimize_component, score_vendor,
    weights_for_priority,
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


V = {
    "vendor_id": "V1", "vendor_name": "A", "component_type": "Brake Pad",
    "active": True, "price": 100.0, "stock_quantity": 5,
    "lead_time_days": 2, "rating": 4.0, "warranty_months": 12,
}

print("Weights sum to 1.0")
for prio, w in WEIGHTS.items():
    check(f"{prio} weights sum 1.0", abs(sum(w.values()) - 1.0) < 1e-9, f"{sum(w.values())}")

print("Eligibility")
check("eligible vendor", is_eligible(V, "Brake Pad")[0] is True)
check("inactive excluded", is_eligible({**V, "active": False}, "Brake Pad")[0] is False)
check("wrong type excluded", is_eligible({**V, "component_type": "Tire"}, "Brake Pad")[0] is False)
check("zero stock excluded", is_eligible({**V, "stock_quantity": 0}, "Brake Pad")[0] is False)
check("invalid rating excluded", is_eligible({**V, "rating": 6}, "Brake Pad")[0] is False)
check("negative price excluded", is_eligible({**V, "price": -1}, "Brake Pad")[0] is False)
check("invalid lead excluded", is_eligible({**V, "lead_time_days": -1}, "Brake Pad")[0] is False)
check("invalid warranty excluded", is_eligible({**V, "warranty_months": -1}, "Brake Pad")[0] is False)
check("None value excluded", is_eligible({**V, "price": None}, "Brake Pad")[0] is False)

print("Normalization single vendor -> all 1.0")
norms = normalize_scores([V])
check("single vendor scores all 1.0",
      norms[0]["price_score"] == 1.0 and norms[0]["availability_score"] == 1.0
      and norms[0]["delivery_score"] == 1.0 and norms[0]["warranty_score"] == 1.0
      and norms[0]["rating_score"] == 0.8)

print("Normalization min-max")
vendors = [
    {**V, "vendor_id": "A", "price": 100.0, "stock_quantity": 2, "lead_time_days": 5, "rating": 4.0, "warranty_months": 18},
    {**V, "vendor_id": "B", "price": 200.0, "stock_quantity": 10, "lead_time_days": 1, "rating": 3.0, "warranty_months": 6},
]
norms = normalize_scores(vendors)
a = next(n for n in norms if n["vendor"]["vendor_id"] == "A")
b = next(n for n in norms if n["vendor"]["vendor_id"] == "B")
check("cheaper vendor price_score 1.0", a["price_score"] == 1.0)
check("expensive vendor price_score 0.0", b["price_score"] == 0.0)
check("faster vendor delivery_score 1.0", b["delivery_score"] == 1.0)
check("slower vendor delivery_score 0.0", a["delivery_score"] == 0.0)
check("higher stock availability 1.0", b["availability_score"] == 1.0)

print("Score breakdown")
w = weights_for_priority("URGENT")
score, breakdown = score_vendor(norms[0], w)
check("score in [0,1]", 0.0 <= score <= 1.0)
check("breakdown has weights/scores/contributions",
      set(breakdown.keys()) == {"weights", "normalized_scores", "weighted_contributions"})
check("contributions sum equals score (approx)",
      abs(sum(breakdown["weighted_contributions"].values()) - score) < 1e-5)

print("Ranking deterministic")
ranked, issues = optimize_component("Brake Pad", vendors, "URGENT")
check("two ranked", len(ranked) == 2)
check("ranks 1..N", [r["rank"] for r in ranked] == [1, 2])
check("no issues", issues == [])
# urgent favors fast+available: B should win despite price
check("urgent: B (fast/available) ranks first", ranked[0]["vendor_id"] == "B")

print("Urgency changes ranking")
ranked_low, _ = optimize_component("Brake Pad", vendors, "LOW")
check("low: A (cheap) ranks first", ranked_low[0]["vendor_id"] == "A")

print("Tie-break")
tie_vendors = [
    {**V, "vendor_id": "X", "price": 150.0, "stock_quantity": 5, "lead_time_days": 3, "rating": 4.0, "warranty_months": 12},
    {**V, "vendor_id": "Y", "price": 150.0, "stock_quantity": 5, "lead_time_days": 3, "rating": 4.0, "warranty_months": 12},
]
ranked_tie, _ = optimize_component("Brake Pad", tie_vendors, "MEDIUM")
check("tie broken by vendor_id", ranked_tie[0]["vendor_id"] == "X" and ranked_tie[1]["vendor_id"] == "Y")

print("No eligible vendor")
ranked_empty, issues = optimize_component("Brake Pad", [{**V, "active": False}], "HIGH")
check("empty ranked", ranked_empty == [])
check("issues recorded", len(issues) >= 1)

print("Actionability")
check("PENDING actionable", is_actionable_recommendation({"priority": "HIGH", "status": "PENDING", "recommended_action": "Schedule replacement"})[0] is True)
check("APPROVED actionable", is_actionable_recommendation({"priority": "MEDIUM", "status": "APPROVED", "recommended_action": "Inspect"})[0] is True)
check("COMPLETED skipped", is_actionable_recommendation({"priority": "HIGH", "status": "COMPLETED", "recommended_action": "x"})[1] == "recommendation_completed")
check("CANCELLED skipped", is_actionable_recommendation({"priority": "HIGH", "status": "CANCELLED", "recommended_action": "x"})[1] == "recommendation_cancelled")
check("MONITOR skipped", is_actionable_recommendation({"priority": "MONITOR", "status": "PENDING", "recommended_action": "Continue routine monitoring"})[1] == "monitor_only_no_vendor_needed")
check("no-action wording skipped", is_actionable_recommendation({"priority": "LOW", "status": "PENDING", "recommended_action": "No immediate maintenance."})[1] == "monitor_only_no_vendor_needed")

print("Currency")
check("currency INR", CURRENCY == "INR")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
