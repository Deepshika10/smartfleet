"""Deterministic notification narrator. No LLM dependency."""

DISCLAIMER = "Advisory only: verify with a qualified technician before acting."


def build_title(category, severity, component_type=None, vehicle_identifier=None):
    base = f"{severity} {category.lower()} alert"
    if component_type and vehicle_identifier:
        base = f"{severity}: {component_type} on {vehicle_identifier}"
    elif component_type:
        base = f"{severity}: {component_type}"
    return base


def build_message(candidate):
    return candidate.get("message", "")
