"""Deterministic cost-forecast narrator. No LLM dependency."""

DISCLAIMER = (
    "Estimates are decision support for simulated prototype data using "
    "unverified placeholder cost assumptions; they are not quotations or "
    "actual expenditure."
)


def build_reasoning(event):
    parts = [event.get("reasoning", "")]
    parts.append(f"Forecast event: {event.get('forecast_event')}.")
    parts.append(f"Estimated cost: {event.get('estimated_cost')}.")
    if event.get("stale_assessment"):
        parts.append("Underlying assessment is stale; refresh before acting.")
    return " ".join(p for p in parts if p)


def build_limitations():
    return [
        "Costs use unverified prototype placeholder assumptions, not vendor quotes.",
        "Only registered component types with cost assumptions are forecasted.",
        "Timing uses min(predicted RUL, maintenance window) as a heuristic.",
        "Scenarios are deterministic rule-based allowances, not statistical intervals.",
        "Forecasts depend on the latest scheduling recommendation per component.",
    ]


def build_assumptions(assumptions, scenario):
    return [
        f"Scenario: {scenario} (optimistic=minimum, expected=all actionable, "
        f"conservative=expected+verification inspections+contingency).",
        f"Currency: {assumptions.get('currency', 'USD')}.",
        f"Contingency percent (conservative only): "
        f"{assumptions.get('contingency_percent', 0.0)}.",
        "Event timing = min(predicted RUL, maintenance window upper days), capped at 90 days.",
        "Replacement cost = part + labor + additional service; inspection = inspection cost.",
    ]
