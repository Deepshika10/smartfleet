"""Canonical SmartFleet component registry.

Single source of truth for supported component types. Backend services,
schemas, and the simulator dispatch through this module. ML modules must
NOT import from here (ML stays independent of backend/FastAPI/DB imports).

Brake Pad entries reference existing implementations by dotted path so the
canonical behavior is never duplicated here.
"""

from dataclasses import dataclass
from typing import Optional, Tuple


class UnknownComponentError(ValueError):
    """Raised when a component type is not registered."""


@dataclass(frozen=True)
class ComponentSpec:
    component_type: str
    operational: bool
    profiles: Tuple[str, ...] = ()
    telemetry_fields: Tuple[str, ...] = ()
    units: Tuple[Tuple[str, str], ...] = ()
    min_readings: int = 20
    model_ref: Optional[str] = None
    health_ref: Optional[str] = None
    notes: str = ""


_REGISTRY: dict[str, ComponentSpec] = {}


def register(spec: ComponentSpec) -> ComponentSpec:
    key = spec.component_type.strip()
    if not key:
        raise ValueError("component_type must be a non-empty string")
    _REGISTRY[key] = ComponentSpec(
        component_type=key,
        operational=spec.operational,
        profiles=tuple(spec.profiles),
        telemetry_fields=tuple(spec.telemetry_fields),
        units=tuple(spec.units),
        min_readings=spec.min_readings,
        model_ref=spec.model_ref,
        health_ref=spec.health_ref,
        notes=spec.notes,
    )
    return _REGISTRY[key]


def get_spec(component_type: str) -> ComponentSpec:
    """Return the registered spec, or raise UnknownComponentError."""
    key = (component_type or "").strip() if isinstance(component_type, str) else ""
    if not key or key not in _REGISTRY:
        raise UnknownComponentError(
            f"Unknown component type: {component_type!r}. "
            f"Supported types: {sorted(_REGISTRY.keys())}"
        )
    return _REGISTRY[key]


def is_operational(component_type: str) -> bool:
    return get_spec(component_type).operational


def supported_types() -> Tuple[str, ...]:
    return tuple(sorted(_REGISTRY.keys()))


def _register_builtin() -> None:
    if _REGISTRY:
        return
    register(
        ComponentSpec(
            component_type="Brake Pad",
            operational=True,
            profiles=("light", "moderate", "heavy", "aggressive"),
            telemetry_fields=(
                "temperature",
                "thickness",
                "braking_frequency",
                "mileage",
            ),
            units=(
                ("temperature", "°C"),
                ("thickness", "mm"),
                ("braking_frequency", "count"),
                ("mileage", "km"),
            ),
            min_readings=20,
            model_ref="ml.prediction.lstm_rul_predictor:predict_rul",
            health_ref="ml.health.health_rules:classify_health",
            notes="Existing implementation; referenced, not duplicated.",
        )
    )
    register(
        ComponentSpec(
            component_type="Tire",
            operational=True,
            profiles=("light", "moderate", "heavy", "aggressive"),
            telemetry_fields=(
                "tread_depth_mm",
                "tire_pressure_psi",
                "tire_temperature_c",
                "mileage",
                "alignment_status",
            ),
            units=(
                ("tread_depth_mm", "mm"),
                ("tire_pressure_psi", "psi"),
                ("tire_temperature_c", "°C"),
                ("mileage", "km"),
                ("alignment_status", "enum:OK|SUSPECT|MISALIGNED"),
            ),
            min_readings=10,
            model_ref="ml.tire.tire_prediction:predict_tire_rul",
            health_ref="ml.tire.tire_health:assess_tire_health",
            notes="Synthetic simulation assumptions; not validated engineering data.",
        )
    )
    register(
        ComponentSpec(
            component_type="Engine Oil",
            operational=True,
            profiles=("light", "moderate", "heavy", "aggressive"),
            telemetry_fields=(
                "oil_temperature_c",
                "oil_viscosity_cst",
                "oil_pressure_bar",
                "oil_contamination_pct",
                "engine_hours",
                "mileage",
            ),
            units=(
                ("oil_temperature_c", "°C"),
                ("oil_viscosity_cst", "cSt"),
                ("oil_pressure_bar", "bar"),
                ("oil_contamination_pct", "%"),
                ("engine_hours", "h"),
                ("mileage", "km"),
            ),
            min_readings=10,
            model_ref="ml.oil.oil_prediction:predict_engine_oil",
            health_ref="ml.oil.oil_health:assess_oil_health",
            notes="Synthetic simulation assumptions; not validated engineering data. "
            "min_readings is an informational readiness threshold, not a validated RUL model.",
        )
    )
    register(
        ComponentSpec(
            component_type="Battery",
            operational=True,
            profiles=("light", "moderate", "heavy", "aggressive"),
            telemetry_fields=(
                "state_of_charge_pct",
                "battery_temperature_c",
                "charge_cycles",
                "internal_resistance_mohm",
                "voltage_v",
                "mileage",
            ),
            units=(
                ("state_of_charge_pct", "%"),
                ("battery_temperature_c", "°C"),
                ("charge_cycles", "EFC"),
                ("internal_resistance_mohm", "mΩ"),
                ("voltage_v", "V"),
                ("mileage", "km"),
            ),
            min_readings=10,
            model_ref="ml.battery.battery_prediction:predict_battery",
            health_ref="ml.battery.battery_health:assess_battery_health",
            notes="Synthetic simulation assumptions; not validated electrochemical data. "
            "min_readings is an informational readiness threshold, not a validated RUL model. "
            "charge_cycles are cumulative Equivalent Full Cycles (1.0 EFC = one full 100%-SoC discharge equivalent).",
        )
    )


_register_builtin()


__all__ = [
    "ComponentSpec",
    "UnknownComponentError",
    "get_spec",
    "is_operational",
    "register",
    "supported_types",
]
