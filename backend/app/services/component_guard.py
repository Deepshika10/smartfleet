"""Shared guard ensuring an endpoint operates on a Brake Pad component.

Centralizes the existence / association / type checks so Brake Pad-only
pipelines (Digital Twin, RUL, uncertainty, failure probability, health,
SHAP) reject non-Brake Pad components with HTTP 422 *before* any
telemetry is read or passed into Brake Pad-specific logic.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.component import Component
from app.models.vehicle import Vehicle


def require_brake_pad_component(
    db: Session, vehicle_id: int, component_id: int
) -> Component:
    """Return the component if it exists, belongs to the vehicle, and is a Brake Pad.

    Raises:
        HTTPException 404: vehicle or component does not exist.
        HTTPException 422: component belongs to a different vehicle, or the
            component is not a Brake Pad.
    """
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise HTTPException(
            status_code=404, detail=f"Vehicle with id {vehicle_id} not found"
        )

    component = db.query(Component).filter(Component.id == component_id).first()
    if component is None:
        raise HTTPException(
            status_code=404, detail=f"Component with id {component_id} not found"
        )

    if component.vehicle_id != vehicle_id:
        raise HTTPException(
            status_code=422,
            detail=f"Component {component_id} does not belong to vehicle {vehicle_id}",
        )

    if component.component_type != "Brake Pad":
        raise HTTPException(
            status_code=422,
            detail=(
                f"Component {component_id} is type "
                f"'{component.component_type}', not Brake Pad"
            ),
        )

    return component


def require_component_types(
    db: Session,
    vehicle_id: int,
    component_id: int,
    allowed_types: tuple[str, ...],
    *,
    purpose: str,
) -> Component:
    """Return the component if it exists, belongs to the vehicle, and has
    one of the allowed component types.

    Leaves ``require_brake_pad_component`` behavior unchanged; this generic
    guard is used by additive component-specific pipelines.
    """
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise HTTPException(
            status_code=404, detail=f"Vehicle with id {vehicle_id} not found"
        )

    component = db.query(Component).filter(Component.id == component_id).first()
    if component is None:
        raise HTTPException(
            status_code=404, detail=f"Component with id {component_id} not found"
        )

    if component.vehicle_id != vehicle_id:
        raise HTTPException(
            status_code=422,
            detail=f"Component {component_id} does not belong to vehicle {vehicle_id}",
        )

    if component.component_type not in allowed_types:
        allowed = ", ".join(allowed_types)
        raise HTTPException(
            status_code=422,
            detail=(
                f"Component {component_id} is type "
                f"'{component.component_type}'; {purpose} supports: {allowed}"
            ),
        )

    return component
