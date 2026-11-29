"""Stateless simulator tick service.

Reuses the existing VehicleState physics from simulator/fleet_simulator.py.
Each call generates and persists exactly one SensorReading. No ML inference,
Digital Twin update, or downstream processing is performed.
"""

import copy
import json
import os
import random
import sys
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from simulator.fleet_simulator import VehicleState, PROFILES  # noqa: E402

CONFIG_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../simulator/live_fleet_config.json")
)

SUPPORTED_SCENARIOS = ("normal", "accelerated")


def _load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
            config = json.load(handle)
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Simulator configuration could not be loaded: {exc}")

    if not isinstance(config, dict) or not isinstance(config.get("vehicles"), list):
        raise ValueError("Simulator configuration is invalid")

    vehicles = {}
    for spec in config["vehicles"]:
        if not isinstance(spec, dict):
            raise ValueError("Simulator configuration contains an invalid vehicle entry")
        vehicle_id = spec.get("vehicle_id")
        profile = spec.get("profile")
        if not isinstance(vehicle_id, str) or not vehicle_id.strip():
            raise ValueError("Simulator configuration contains an invalid vehicle_id")
        if profile not in PROFILES:
            raise ValueError(f"Simulator configuration contains an unknown profile: {profile}")
        if "start_thickness_mm" not in spec or "start_mileage_km" not in spec:
            raise ValueError(f"Simulator configuration is missing initial values for {vehicle_id}")
        vehicles[vehicle_id] = spec

    if not vehicles:
        raise ValueError("Simulator configuration does not contain any vehicles")
    return vehicles


def get_simulator_config():
    vehicles = _load_config()
    return {
        "vehicles": [
            {
                "vehicle_id": spec["vehicle_id"],
                "profile": spec["profile"],
                "start_thickness_mm": float(spec["start_thickness_mm"]),
                "start_mileage_km": float(spec["start_mileage_km"]),
                "component_type": "Brake Pad",
            }
            for spec in vehicles.values()
        ],
        "profiles": sorted(PROFILES.keys()),
        "scenarios": list(SUPPORTED_SCENARIOS),
    }


def _scenario_profile(base_profile, scenario):
    profile = copy.deepcopy(base_profile)
    if scenario == "normal":
        return profile
    if scenario == "accelerated":
        profile["wear_lo"] = float(profile["wear_lo"]) * 2.0
        profile["wear_hi"] = float(profile["wear_hi"]) * 2.0
        profile["temp_offset"] = float(profile.get("temp_offset", 0.0)) + 5.0
        return profile
    raise ValueError(f"Unsupported scenario: {scenario}")


def run_simulation_tick(db: Session, vehicle_id: int, component_id: int,
                       profile: str, scenario: str = "normal",
                       seed: int | None = None):
    if profile not in PROFILES:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")
    if scenario not in SUPPORTED_SCENARIOS:
        raise HTTPException(status_code=422, detail=f"Unsupported scenario: {scenario}")

    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")

    component = db.query(Component).filter(Component.id == component_id).first()
    if component is None:
        raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(
            status_code=422,
            detail=f"Component {component_id} does not belong to vehicle {vehicle_id}",
        )
    if component.component_type != "Brake Pad":
        raise HTTPException(status_code=422, detail="Simulator supports Brake Pad components only")

    try:
        config_vehicles = _load_config()
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    spec = config_vehicles.get(vehicle.vehicle_id)
    if spec is None:
        raise HTTPException(
            status_code=404,
            detail=f"Vehicle {vehicle.vehicle_id} is not configured for simulation",
        )
    if spec["profile"] != profile:
        raise HTTPException(
            status_code=422,
            detail=f"Profile '{profile}' does not match configured profile '{spec['profile']}'",
        )

    base_profile = PROFILES[profile]
    adjusted_profile = _scenario_profile(base_profile, scenario)

    latest = (
        db.query(SensorReading)
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .order_by(SensorReading.timestamp.desc(), SensorReading.id.desc())
        .first()
    )

    rng_seed = seed if seed is not None else 42
    reading_count = (
        db.query(SensorReading)
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .count()
    )
    rng = random.Random(rng_seed + reading_count)

    state = VehicleState(spec, copy.deepcopy(adjusted_profile), rng)
    if latest is not None:
        # Continue from persisted state. Never initialize above persisted thickness.
        state.thickness = min(float(spec["start_thickness_mm"]), float(latest.thickness))
        state.mileage = max(float(spec["start_mileage_km"]), float(latest.mileage))
        state.temperature = float(latest.temperature)
        state.braking_frequency = int(latest.braking_frequency)

    reading = state.next_reading(vehicle_id, component_id)

    db_reading = SensorReading(
        vehicle_id=vehicle_id,
        component_id=component_id,
        temperature=reading["temperature"],
        thickness=reading["thickness"],
        braking_frequency=reading["braking_frequency"],
        mileage=reading["mileage"],
    )
    db.add(db_reading)
    try:
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to persist simulation reading: {exc}")
    db.refresh(db_reading)

    new_count = reading_count + 1
    return {
        "reading_id": db_reading.id,
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "temperature": db_reading.temperature,
        "thickness": db_reading.thickness,
        "braking_frequency": db_reading.braking_frequency,
        "mileage": db_reading.mileage,
        "timestamp": db_reading.timestamp.isoformat() if db_reading.timestamp else None,
        "reading_count": new_count,
        "has_enough_for_lstm": new_count >= 20,
        "profile": profile,
        "scenario": scenario,
    }
