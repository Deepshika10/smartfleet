"""Deterministic procurement narrator. No LLM dependency."""

DISCLAIMER = (
    "Simulated procurement request only. Not a purchase order, payment, or "
    "external vendor commitment. Verify terms with a qualified procurement officer."
)


def build_reasoning(request_id, vehicle_identifier, component_type, priority,
                    vendor_name, quantity, unit_price, total, currency,
                    delivery, stale_assessment, stale_vendor, discrepancy):
    text = (
        f"Procurement request generated for {component_type} on "
        f"{vehicle_identifier}: {quantity} x {vendor_name} at "
        f"{unit_price} {currency} (total {total}), estimated delivery "
        f"{delivery} days. Priority {priority}. {DISCLAIMER}"
    )
    if stale_assessment:
        text += " Underlying health assessment is stale; refresh before approval."
    if stale_vendor:
        text += " Underlying vendor recommendation is stale; refresh before approval."
    if discrepancy:
        text += " Vendor data changed since optimization: " + ", ".join(discrepancy) + "."
    return text


def build_disclaimer():
    return DISCLAIMER
