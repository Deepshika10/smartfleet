"""Deterministic vendor optimization narrator. No LLM dependency."""

DISCLAIMER = (
    "Advisory only: synthetic prototype vendor data, not a purchase order. "
    "Verify availability, pricing and terms with the vendor before ordering."
)


def build_reasoning(vehicle_identifier, component_type, priority, best, ranked,
                    stale):
    if best is None:
        return (
            f"No eligible vendor found for {component_type} on "
            f"{vehicle_identifier}. Review vendor data and stock availability. "
            f"{DISCLAIMER}"
        )
    breakdown = best["score_breakdown"]
    weights = breakdown["weights"]
    contributions = breakdown["weighted_contributions"]
    top_factor = max(contributions, key=lambda k: contributions[k])
    text = (
        f"Recommended vendor: {best['vendor_name']} (score {best['score']}) "
        f"for {component_type} on {vehicle_identifier} (priority {priority}). "
        f"Top contributing factor: {top_factor} "
        f"(weight {weights[top_factor]}). "
        f"Urgency-adjusted weights: {weights}. {DISCLAIMER}"
    )
    if stale:
        text += " Underlying assessment is stale; verify before acting."
    return text


def build_disclaimer():
    return DISCLAIMER
