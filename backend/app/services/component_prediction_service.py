"""On-demand predictive analytics service for Tire, Engine Oil and Battery.

Reads only persisted SensorReading rows for the selected vehicle/component and
maps only that component's dedicated telemetry fields into component-specific
ML modules. No synthetic CSV data is ever mixed into API telemetry, and no
prediction is fabricated when data is insufficient.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.sensor_reading import SensorReading
from app.services.component_guard import require_component_types
from ml.battery.battery_prediction import predict_battery
from ml.oil.oil_prediction import predict_engine_oil
from ml.tire.tire_prediction import predict_tire_rul

SUPPORTED_COMPONENT_TYPES = ("Tire", "Engine Oil", "Battery")

# Dedicated fields per component. Shared identity/time fields are added below.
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


def _reading_to_record(reading: SensorReading, component_type: str) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": reading.id,
        "vehicle_id": reading.vehicle_id,
        "component_id": reading.component_id,
        "timestamp": reading.timestamp,
        "mileage": reading.mileage,
    }
    for field in _COMPONENT_FIELDS[component_type]:
        record[field] = getattr(reading, field)
    return record


def predict_component_analytics(
    db: Session, vehicle_id: int, component_id: int
) -> dict[str, Any]:
    """Validate association/type, load persisted telemetry, return envelope."""
    component = require_component_types(
        db,
        vehicle_id,
        component_id,
        SUPPORTED_COMPONENT_TYPES,
        purpose="component predictions",
    )
    component_type = component.component_type

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id,
        )
        .order_by(SensorReading.timestamp.asc(), SensorReading.id.asc())
        .all()
    )
    records = [_reading_to_record(reading, component_type) for reading in readings]

    if component_type == "Tire":
        envelope = predict_tire_rul(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    elif component_type == "Engine Oil":
        envelope = predict_engine_oil(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    elif component_type == "Battery":
        envelope = predict_battery(
            records, vehicle_id=vehicle_id, component_id=component_id
        )
    else:  # pragma: no cover - guarded above
        raise ValueError(f"Unsupported component type: {component_type}")

    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        **envelope,
    }


__all__ = [
    "SUPPORTED_COMPONENT_TYPES",
    "predict_component_analytics",
]
