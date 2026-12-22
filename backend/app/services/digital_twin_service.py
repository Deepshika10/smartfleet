"""Digital Twin health/degradation helpers.

The Brake Pad functions (``calculate_health_score``,
``calculate_degradation_rate``, ``determine_status``) are legacy and are kept
byte-for-byte unchanged so existing Brake Pad behavior is preserved.

The component-aware helpers below dispatch Tire / Engine Oil / Battery to the
Stage 1 health strategies and serialize persisted ``DigitalTwinState`` rows.
They never run prediction inference and never fabricate a zero health score or
degradation rate.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Iterable, Optional

from app.models.digital_twin import DigitalTwinState
from ml.battery.battery_health import assess_battery_health
from ml.oil.oil_health import assess_oil_health
from ml.tire.tire_health import assess_tire_health

SUPPORTED_COMPONENT_TYPES = ("Brake Pad", "Tire", "Engine Oil", "Battery")
NON_BRAKE_COMPONENT_TYPES = ("Tire", "Engine Oil", "Battery")

# Dedicated telemetry fields per non-Brake component. Mirrors the fields the
# Stage 1 extraction modules read; never falls back to Brake carrier columns.
_COMPONENT_FIELDS = {
    "Tire": (
        "tread_depth_mm",
        "tire_pressure_psi",
        "tire_temperature_c",
        "alignment_status",
    ),
    "Engine Oil": (
        "oil_temperature_c",
        "oil_viscosity_cst",
        "oil_pressure_bar",
        "oil_contamination_pct",
        "engine_hours",
    ),
    "Battery": (
        "state_of_charge_pct",
        "battery_temperature_c",
        "charge_cycles",
        "internal_resistance_mohm",
        "voltage_v",
    ),
}


def reading_to_record(reading: Any, component_type: str) -> dict:
    """Map a persisted SensorReading to an ML telemetry record.

    Only the selected component's dedicated fields are copied. Identity and
    time fields are shared. Brake carrier columns are never exposed to
    non-Brake strategies.
    """
    record = {
        "id": getattr(reading, "id", None),
        "vehicle_id": getattr(reading, "vehicle_id", None),
        "component_id": getattr(reading, "component_id", None),
        "timestamp": getattr(reading, "timestamp", None),
        "mileage": getattr(reading, "mileage", None),
    }
    if component_type == "Brake Pad":
        record.update(
            {
                "temperature": getattr(reading, "temperature", None),
                "thickness": getattr(reading, "thickness", None),
                "braking_frequency": getattr(reading, "braking_frequency", None),
            }
        )
    else:
        for field in _COMPONENT_FIELDS[component_type]:
            record[field] = getattr(reading, field, None)
    return record


def assess_component_health(
    component_type: str,
    records: Iterable[Any],
    *,
    vehicle_id: int,
    component_id: int,
) -> dict:
    """Dispatch non-Brake components to their Stage 1 health strategy."""
    if component_type == "Tire":
        return assess_tire_health(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    if component_type == "Engine Oil":
        return assess_oil_health(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    if component_type == "Battery":
        return assess_battery_health(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    raise ValueError(f"Unsupported non-Brake component type: {component_type}")


def telemetry_snapshot(reading: Any, component_type: str) -> dict:
    """Build the JSON-safe latest telemetry snapshot for a component."""
    if reading is None:
        return {}
    snapshot = {
        "reading_id": getattr(reading, "id", None),
        "timestamp": getattr(reading, "timestamp", None),
        "mileage": getattr(reading, "mileage", None),
    }
    if component_type == "Brake Pad":
        snapshot.update(
            {
                "temperature": getattr(reading, "temperature", None),
                "thickness": getattr(reading, "thickness", None),
                "braking_frequency": getattr(reading, "braking_frequency", None),
            }
        )
    else:
        for field in _COMPONENT_FIELDS[component_type]:
            snapshot[field] = getattr(reading, field, None)
    return snapshot


def _json_dumps(value: Any) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def _json_loads(value: Optional[str]) -> dict:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def build_state_from_health(
    health_result: dict,
    *,
    reading: Any,
    last_updated: Optional[datetime] = None,
) -> DigitalTwinState:
    """Create a ``DigitalTwinState`` from a Stage 1 health result.

    Unavailable health/degradation is stored as NULL, never as zero. The
    component type, native degradation unit/metric/basis, confidence, JSON
    context and telemetry snapshot are all persisted.
    """
    component_type = health_result["component_type"]
    degradation = health_result.get("degradation") or {}
    degradation_available = bool(degradation.get("available"))
    health_context = {
        "health_status": health_result.get("health_status"),
        "health_indicators": health_result.get("health_indicators", []),
        "abnormal_flags": health_result.get("abnormal_flags", []),
        "data_sufficiency": health_result.get("data_sufficiency", {}),
        "quality_flags": health_result.get("quality_flags", []),
        "reasons": health_result.get("reasons", []),
        "explanation": health_result.get("explanation", {}),
        "assumptions": health_result.get("assumptions", []),
        "strategy": health_result.get("strategy", {}),
        "details": health_result.get("details", {}),
        "degradation": degradation,
    }
    return DigitalTwinState(
        vehicle_id=getattr(reading, "vehicle_id", None),
        component_id=getattr(reading, "component_id", None),
        component_type=component_type,
        health_score=health_result.get("health_score"),
        degradation_rate=(
            degradation.get("value") if degradation_available else None
        ),
        degradation_available=degradation_available,
        degradation_metric=degradation.get("metric"),
        degradation_unit=degradation.get("unit"),
        degradation_basis=degradation.get("basis"),
        health_confidence=health_result.get("confidence"),
        health_context=_json_dumps(health_context),
        telemetry_snapshot=_json_dumps(
            telemetry_snapshot(reading, component_type)
        ),
        data_provenance=health_result.get("data_provenance"),
        status=health_result.get("health_status"),
        last_updated=last_updated or datetime.utcnow(),
    )


def _legacy_degradation(state: DigitalTwinState) -> dict:
    """Describe a row's degradation, deriving legacy Brake metadata if absent."""
    available = (
        state.degradation_available
        if state.degradation_available is not None
        else (state.degradation_rate is not None)
    )
    return {
        "available": bool(available),
        "value": state.degradation_rate if available else None,
        "metric": state.degradation_metric
        or ("thickness" if state.component_type in (None, "Brake Pad") else None),
        "unit": state.degradation_unit
        or ("mm/km" if state.component_type in (None, "Brake Pad") else None),
        "basis": state.degradation_basis
        or (
            "legacy_brake_formula"
            if state.component_type in (None, "Brake Pad")
            else None
        ),
        "reason": None if available else "unavailable",
        "details": {},
    }


def serialize_state(
    state: DigitalTwinState,
    *,
    component_type: Optional[str] = None,
) -> dict:
    """Serialize a persisted state with backward-compatible flat fields.

    Legacy Brake Pad flat keys are always present. Component-aware metadata is
    additive and derived from stored context, or synthesized for legacy rows.
    """
    resolved_type = state.component_type or component_type
    context = _json_loads(state.health_context)
    telemetry = _json_loads(state.telemetry_snapshot)
    degradation = context.get("degradation") or _legacy_degradation(state)

    return {
        # Existing Brake Pad flat contract (unchanged keys and semantics).
        "vehicle_id": state.vehicle_id,
        "component_id": state.component_id,
        "health_score": state.health_score,
        "degradation_rate": state.degradation_rate,
        "temperature": state.current_temperature,
        "thickness": state.current_thickness,
        "braking_frequency": state.current_braking_frequency,
        "mileage": state.current_mileage,
        "status": state.status,
        "last_updated": state.last_updated,
        # Additive component-aware metadata.
        "id": state.id,
        "component_type": resolved_type,
        "health_status": context.get("health_status", state.status),
        "health_confidence": state.health_confidence,
        "degradation": degradation,
        "health_indicators": context.get("health_indicators", []),
        "abnormal_flags": context.get("abnormal_flags", []),
        "data_sufficiency": context.get("data_sufficiency", {}),
        "quality_flags": context.get("quality_flags", []),
        "reasons": context.get("reasons", []),
        "explanation": context.get("explanation", {}),
        "assumptions": context.get("assumptions", []),
        "strategy": context.get("strategy", {}),
        "telemetry": telemetry,
        "data_provenance": state.data_provenance,
    }


__all__ = [
    "NON_BRAKE_COMPONENT_TYPES",
    "SUPPORTED_COMPONENT_TYPES",
    "assess_component_health",
    "build_state_from_health",
    "calculate_degradation_rate",
    "calculate_health_score",
    "determine_status",
    "reading_to_record",
    "serialize_state",
    "telemetry_snapshot",
]


def calculate_health_score(
    thickness,
    temperature,
    braking_frequency
):
    """
    Calculate brake-pad health score from 0 to 100.
    """

    # -----------------------------
    # Thickness score
    # -----------------------------

    # New brake pad ≈ 10 mm
    # Critical thickness ≈ 3 mm

    thickness_score = (
        (thickness - 3) / (10 - 3)
    ) * 100

    thickness_score = max(
        0,
        min(100, thickness_score)
    )

    # -----------------------------
    # Temperature score
    # -----------------------------

    if temperature <= 70:

        temperature_score = 100

    elif temperature <= 100:

        temperature_score = (
            100 -
            ((temperature - 70) / 30) * 40
        )

    else:

        temperature_score = 40

    # -----------------------------
    # Braking frequency score
    # -----------------------------

    if braking_frequency <= 10:

        braking_score = 100

    elif braking_frequency <= 25:

        braking_score = (
            100 -
            ((braking_frequency - 10) / 15) * 30
        )

    else:

        braking_score = 60

    # -----------------------------
    # Final health score
    # -----------------------------

    health_score = (
        thickness_score * 0.6
        + temperature_score * 0.2
        + braking_score * 0.2
    )

    return round(health_score, 2)

def calculate_degradation_rate(
    previous_thickness,
    current_thickness,
    mileage_difference
):
    """
    Calculate brake-pad thickness degradation rate in mm/km.
    """

    if mileage_difference <= 0:
        return 0.0

    thickness_loss = (
        previous_thickness -
        current_thickness
    )

    if thickness_loss <= 0:
        return 0.0

    degradation_rate = (
        thickness_loss /
        mileage_difference
    )

    return round(
        max(0.0, degradation_rate),
        4
    )

def determine_status(health_score):

    if health_score >= 70:

        return "HEALTHY"

    elif health_score >= 40:

        return "WARNING"

    else:

        return "CRITICAL"