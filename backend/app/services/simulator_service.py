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
from simulator.fleet_simulator import VehicleState, PROFILES, TireState, TIRE_PROFILES, EngineOilState, OIL_PROFILES, BatteryState, BATTERY_PROFILES  # noqa: E402

from app.components.registry import UnknownComponentError, get_spec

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
        if profile not in PROFILES and profile not in TIRE_PROFILES and profile not in OIL_PROFILES and profile not in BATTERY_PROFILES:
            raise ValueError(f"Simulator configuration contains an unknown profile: {profile}")
        if "start_mileage_km" not in spec:
            raise ValueError(f"Simulator configuration is missing initial values for {vehicle_id}")
        if ("start_thickness_mm" not in spec and "start_tread_mm" not in spec
                and "start_viscosity_cst" not in spec
                and "start_soc_pct" not in spec):
            raise ValueError(f"Simulator configuration is missing initial values for {vehicle_id}")
        vehicles[vehicle_id] = spec

    if not vehicles:
        raise ValueError("Simulator configuration does not contain any vehicles")
    return vehicles


def get_simulator_config(db: Session | None = None, component_id: int | None = None):
    """Return simulator configuration with per-vehicle component types.

    When ``db`` is supplied, each configured vehicle's component type is
    derived from its actual associated components. A vehicle with no
    components, or a missing vehicle, raises a ValueError. A vehicle with
    multiple component types and no selection gets an explicit
    ``component_type: None`` entry (ambiguity signal, never a silent
    default); the per-component ``components`` matrix carries the full
    resolution. ``db=None`` preserves the legacy Brake Pad default for
    contexts without database access (tests, offline tooling).

    When ``component_id`` is supplied (requires ``db``), the component is
    resolved by primary key; its owning vehicle must be a configured
    vehicle, otherwise a ValueError is raised. The matching entry resolves
    from that exact component, even among several same-type components;
    other entries are derived normally (single-type vehicles resolve;
    other multi-type vehicles also report explicit null ambiguity).
    Omitting ``component_id`` never raises for multi-type vehicles;
    ambiguity is reported explicitly in ``vehicles[]`` and fully resolved
    in ``components[]``.
    """
    if component_id is not None and db is None:
        raise ValueError("component_id selection requires database access")
    vehicles = _load_config()
    selected = None
    if component_id is not None:
        # db is not None here (checked above).
        selected = db.query(Component).filter(
            Component.id == component_id).first()
        if selected is None:
            raise ValueError(f"Component {component_id} not found")
        selected_vehicle = db.query(Vehicle).filter(
            Vehicle.id == selected.vehicle_id).first()
        if selected_vehicle is None or \
                selected_vehicle.vehicle_id not in vehicles:
            raise ValueError(
                f"Component {component_id} does not belong to a configured vehicle")
    entries = []
    component_entries = []
    selected_consumed = False
    for spec in vehicles.values():
        component_type = "Brake Pad"
        selected_component_id = None
        start_thickness_mm = float(spec.get(
            "start_thickness_mm",
            spec.get("start_tread_mm", 8.0)))
        start_mileage_km = float(spec["start_mileage_km"])
        if db is not None:
            vehicle = db.query(Vehicle).filter(
                Vehicle.vehicle_id == spec["vehicle_id"]).first()
            if vehicle is None:
                raise ValueError(
                    f"Vehicle {spec['vehicle_id']} is not found in database")
            components = db.query(Component).filter(
                Component.vehicle_id == vehicle.id).all()
            if selected is not None and vehicle.id == selected.vehicle_id:
                # The requested component belongs to this vehicle: resolve
                # from it exactly, even among several same-type components.
                component_type = selected.component_type
                selected_component_id = selected.id
                selected_consumed = True
            elif selected is not None:
                # Requested component belongs elsewhere: derive this entry
                # normally (single unambiguous type only).
                types = sorted({row.component_type for row in components})
                if not types:
                    raise ValueError(
                        f"Vehicle {spec['vehicle_id']} has no components")
                if len(types) > 1:
                    raise ValueError(
                        f"Vehicle {spec['vehicle_id']} has ambiguous component "
                        f"types {types}")
                component_type = types[0]
            else:
                types = sorted({row.component_type for row in components})
                if not types:
                    raise ValueError(
                        f"Vehicle {spec['vehicle_id']} has no components")
                if len(types) > 1:
                    # Multi-type vehicle without a selection: report explicit
                    # ambiguity instead of silently choosing a component.
                    # The per-component matrix below carries the resolution.
                    component_type = None
                else:
                    component_type = types[0]
            for row in components:
                component_entries.append(
                    {
                        "vehicle_id": spec["vehicle_id"],
                        "component_id": row.id,
                        "component_type": row.component_type,
                        "profile": spec["profile"],
                        "start_thickness_mm": start_thickness_mm,
                        "start_mileage_km": start_mileage_km,
                    }
                )
        entries.append(
            {
                "vehicle_id": spec["vehicle_id"],
                "profile": spec["profile"],
                "start_thickness_mm": start_thickness_mm,
                "start_mileage_km": start_mileage_km,
                "component_type": component_type,
                "component_id": selected_component_id,
            }
        )
    if selected is not None and not selected_consumed:
        raise ValueError(
            f"Component {component_id} does not belong to a configured vehicle")
    return {
        "vehicles": entries,
        "components": component_entries,
        "profiles": sorted(PROFILES.keys()),
        "scenarios": list(SUPPORTED_SCENARIOS),
    }


def _scenario_profile(base_profile, scenario):
    profile = copy.deepcopy(base_profile)
    if scenario == "normal":
        return profile
    if scenario == "accelerated":
        # Only wear-based (brake/tire) profiles carry wear_lo/wear_hi.
        # Engine Oil and Battery profiles use degradation-specific keys and
        # must not gain fake wear values; they still get the thermal uplift.
        if "wear_lo" in profile and "wear_hi" in profile:
            profile["wear_lo"] = float(profile["wear_lo"]) * 2.0
            profile["wear_hi"] = float(profile["wear_hi"]) * 2.0
        profile["temp_offset"] = float(profile.get("temp_offset", 0.0)) + 5.0
        return profile
    raise ValueError(f"Unsupported scenario: {scenario}")


def run_simulation_tick(db: Session, vehicle_id: int, component_id: int,
                       profile: str, scenario: str = "normal",
                       seed: int | None = None):
    if scenario not in SUPPORTED_SCENARIOS:
        raise HTTPException(status_code=422, detail=f"Unsupported scenario: {scenario}")
    # Fail fast on unknown profiles before any database access, matching the
    # original validation order. Brake, tire, oil, and battery profile sets are checked
    # together here; the per-component check happens after dispatch.
    if profile not in PROFILES and profile not in TIRE_PROFILES and profile not in OIL_PROFILES and profile not in BATTERY_PROFILES:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")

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

    try:
        spec_meta = get_spec(component.component_type)
    except UnknownComponentError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not spec_meta.operational:
        raise HTTPException(
            status_code=422,
            detail=f"Component type '{component.component_type}' is planned but not operational",
        )

    if component.component_type == "Tire":
        return _run_tire_tick(
            db, vehicle, component, profile, scenario, seed,
        )

    if component.component_type == "Engine Oil":
        return _run_engine_oil_tick(
            db, vehicle, component, profile, scenario, seed,
        )

    if component.component_type == "Battery":
        return _run_battery_tick(
            db, vehicle, component, profile, scenario, seed,
        )

    return _run_brake_tick(db, vehicle, component, profile, scenario, seed)


def _run_brake_tick(db, vehicle, component, profile, scenario, seed):
    vehicle_id = vehicle.id
    component_id = component.id
    if profile not in PROFILES:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")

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
        "meets_minimum_readings": new_count >= 20,
        "min_readings_required": 20,
        "profile": profile,
        "scenario": scenario,
    }


def _run_tire_tick(db, vehicle, component, profile, scenario, seed):
    """Single tire simulation tick.

    Reuses TireState physics; persists exactly one SensorReading row.
    No ML inference, Digital Twin update, or downstream processing.
    Tire telemetry is stored in dedicated columns (tread_depth_mm,
    tire_pressure_psi, tire_temperature_c, alignment_status); legacy
    carrier columns (temperature, thickness, braking_frequency) are
    explicitly NULL for new rows. Historical rows written before the
    Phase-2 migration may carry values in the legacy carriers instead;
    restoration below prefers dedicated fields with carrier fallback.
    """
    vehicle_id = vehicle.id
    component_id = component.id

    spec_meta = get_spec("Tire")
    if profile not in TIRE_PROFILES or profile not in spec_meta.profiles:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")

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

    start_tread = float(spec.get("start_tread_mm", 8.0))
    start_mileage = float(spec.get("start_mileage_km", 0.0))

    base_profile = TIRE_PROFILES[profile]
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

    state = TireState(
        {"start_tread_mm": start_tread, "start_mileage_km": start_mileage},
        copy.deepcopy(adjusted_profile),
        rng,
        seed=rng_seed,
    )
    if latest is not None:
        if latest.mileage is None:
            raise HTTPException(status_code=422, detail="Latest reading has no mileage; cannot continue tire simulation")
        # Continue from persisted state. Prefer dedicated Phase-2 columns;
        # fall back to legacy Stage-1 carriers (thickness/temperature) for
        # historical rows written before the migration.
        dedicated_tread = getattr(latest, "tread_depth_mm", None)
        if dedicated_tread is not None:
            persisted_tread = dedicated_tread
        else:
            persisted_tread = latest.thickness if latest.thickness is not None else start_tread
        state.tread_depth_mm = min(float(start_tread), float(persisted_tread))
        state.mileage = max(float(start_mileage), float(latest.mileage))
        state.tick_index = reading_count
        dedicated_temp = getattr(latest, "tire_temperature_c", None)
        if dedicated_temp is not None:
            state.tire_temperature_c = float(dedicated_temp)
        elif latest.temperature is not None:
            state.tire_temperature_c = float(latest.temperature)
        dedicated_pressure = getattr(latest, "tire_pressure_psi", None)
        if dedicated_pressure is not None:
            state.tire_pressure_psi = float(dedicated_pressure)
        # Historical records written before Phase 2 have no persisted
        # alignment; for those rows alignment falls back to the deterministic
        # seed-based function (requiring the same seed for continuity),
        # while new records restore alignment exactly from persistence.
        persisted_alignment = getattr(latest, "alignment_status", None)
        if isinstance(persisted_alignment, str) and persisted_alignment in (
            "OK", "SUSPECT", "MISALIGNED",
        ):
            state.alignment_status = persisted_alignment

    reading = state.next_reading(vehicle_id, component_id)

    monotonic_violations = []
    if latest is not None and latest.mileage is not None:
        from app.schemas.tire import validate_mileage_monotonic

        monotonic_violations = validate_mileage_monotonic(
            reading["mileage"], float(latest.mileage)
        )
    if monotonic_violations:
        raise HTTPException(
            status_code=500,
            detail=f"Tire simulation produced non-monotonic mileage: {monotonic_violations}",
        )

    db_reading = SensorReading(
        vehicle_id=vehicle_id,
        component_id=component_id,
        tread_depth_mm=reading["tread_depth_mm"],
        tire_pressure_psi=reading["tire_pressure_psi"],
        tire_temperature_c=reading["tire_temperature_c"],
        alignment_status=reading["alignment_status"],
        temperature=None,
        thickness=None,
        braking_frequency=None,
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
        "tread_depth_mm": reading["tread_depth_mm"],
        "tire_pressure_psi": reading["tire_pressure_psi"],
        "tire_temperature_c": reading["tire_temperature_c"],
        "mileage": db_reading.mileage,
        "alignment_status": reading["alignment_status"],
        "timestamp": db_reading.timestamp.isoformat() if db_reading.timestamp else None,
        "reading_count": new_count,
        # has_enough_for_lstm is Brake Pad LSTM-specific and always False for
        # tires; use meets_minimum_readings for the component-agnostic gate.
        "has_enough_for_lstm": False,
        "meets_minimum_readings": new_count >= spec_meta.min_readings,
        "min_readings_required": spec_meta.min_readings,
        "profile": profile,
        "scenario": scenario,
    }


def _run_engine_oil_tick(db, vehicle, component, profile, scenario, seed):
    """Single Engine Oil simulation tick.

    Reuses EngineOilState physics; persists exactly one SensorReading row.
    No ML inference, Digital Twin update, or downstream processing.
    Oil telemetry is stored in dedicated columns; mileage is reused; legacy
    Brake Pad and Tire carrier columns are explicitly NULL for new rows.
    """
    vehicle_id = vehicle.id
    component_id = component.id

    spec_meta = get_spec("Engine Oil")
    if profile not in OIL_PROFILES or profile not in spec_meta.profiles:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")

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

    start_viscosity = float(spec.get("start_viscosity_cst", 11.5))
    start_hours = float(spec.get("start_engine_hours", 0.0))
    start_mileage = float(spec.get("start_mileage_km", 0.0))

    base_profile = OIL_PROFILES[profile]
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

    state = EngineOilState(
        {"start_viscosity_cst": start_viscosity,
         "start_engine_hours": start_hours,
         "start_mileage_km": start_mileage},
        copy.deepcopy(adjusted_profile),
        rng,
        seed=rng_seed,
    )
    if latest is not None:
        if latest.mileage is None:
            raise HTTPException(status_code=422, detail="Latest reading has no mileage; cannot continue engine oil simulation")
        # Restore each persisted field independently. NULL dedicated values
        # fall back to documented conservative initialization; never read
        # another component's telemetry.
        if latest.oil_viscosity_cst is not None:
            state.oil_viscosity_cst = float(latest.oil_viscosity_cst)
        if latest.oil_contamination_pct is not None:
            state.oil_contamination_pct = float(latest.oil_contamination_pct)
        if latest.oil_pressure_bar is not None:
            state.oil_pressure_bar = float(latest.oil_pressure_bar)
        if latest.oil_temperature_c is not None:
            state.oil_temperature_c = float(latest.oil_temperature_c)
        if latest.engine_hours is not None:
            state.engine_hours = float(latest.engine_hours)
        state.mileage = max(float(start_mileage), float(latest.mileage))
        state.tick_index = reading_count

    reading = state.next_reading(vehicle_id, component_id)

    monotonic_violations = []
    if latest is not None:
        if latest.mileage is not None:
            from app.schemas.tire import validate_mileage_monotonic

            monotonic_violations.extend(validate_mileage_monotonic(
                reading["mileage"], float(latest.mileage)
            ))
        if latest.engine_hours is not None:
            from app.schemas.engine_oil import validate_engine_hours_monotonic

            monotonic_violations.extend(validate_engine_hours_monotonic(
                reading["engine_hours"], float(latest.engine_hours)
            ))
    if monotonic_violations:
        raise HTTPException(
            status_code=500,
            detail=f"Engine oil simulation produced non-monotonic counters: {monotonic_violations}",
        )

    db_reading = SensorReading(
        vehicle_id=vehicle_id,
        component_id=component_id,
        oil_temperature_c=reading["oil_temperature_c"],
        oil_viscosity_cst=reading["oil_viscosity_cst"],
        oil_pressure_bar=reading["oil_pressure_bar"],
        oil_contamination_pct=reading["oil_contamination_pct"],
        engine_hours=reading["engine_hours"],
        temperature=None,
        thickness=None,
        braking_frequency=None,
        tread_depth_mm=None,
        tire_pressure_psi=None,
        tire_temperature_c=None,
        alignment_status=None,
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
        "oil_temperature_c": reading["oil_temperature_c"],
        "oil_viscosity_cst": reading["oil_viscosity_cst"],
        "oil_pressure_bar": reading["oil_pressure_bar"],
        "oil_contamination_pct": reading["oil_contamination_pct"],
        "engine_hours": reading["engine_hours"],
        "mileage": db_reading.mileage,
        "timestamp": db_reading.timestamp.isoformat() if db_reading.timestamp else None,
        "reading_count": new_count,
        # has_enough_for_lstm is Brake Pad LSTM-specific and always False for
        # Engine Oil; use meets_minimum_readings for the component-agnostic gate.
        "has_enough_for_lstm": False,
        "meets_minimum_readings": new_count >= spec_meta.min_readings,
        "min_readings_required": spec_meta.min_readings,
        "profile": profile,
        "scenario": scenario,
    }


def _run_battery_tick(db, vehicle, component, profile, scenario, seed):
    """Single Battery simulation tick.

    Reuses BatteryState physics; persists exactly one SensorReading row.
    No ML inference, Digital Twin update, or downstream processing.
    Battery telemetry is stored in dedicated columns; mileage is reused;
    all Brake Pad, Tire, and Engine Oil carrier columns are explicitly
    NULL for new rows.
    """
    vehicle_id = vehicle.id
    component_id = component.id

    spec_meta = get_spec("Battery")
    if profile not in BATTERY_PROFILES or profile not in spec_meta.profiles:
        raise HTTPException(status_code=422, detail=f"Unsupported profile: {profile}")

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

    start_soc = float(spec.get("start_soc_pct", 85.0))
    start_resistance = float(spec.get("start_resistance_mohm", 45.0))
    start_mileage = float(spec.get("start_mileage_km", 0.0))

    base_profile = BATTERY_PROFILES[profile]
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

    state = BatteryState(
        {"start_soc_pct": start_soc,
         "start_resistance_mohm": start_resistance,
         "start_mileage_km": start_mileage},
        copy.deepcopy(adjusted_profile),
        rng,
        seed=rng_seed,
    )
    if latest is not None:
        if latest.mileage is None:
            raise HTTPException(status_code=422, detail="Latest reading has no mileage; cannot continue battery simulation")
        # Restore each persisted field independently from its dedicated
        # column. NULL fields fall back to documented conservative
        # initialization; never read another component's telemetry and
        # never use carrier-column fallbacks.
        if latest.state_of_charge_pct is not None:
            state.state_of_charge_pct = float(latest.state_of_charge_pct)
        if latest.battery_temperature_c is not None:
            state.battery_temperature_c = float(latest.battery_temperature_c)
        if latest.charge_cycles is not None:
            state.charge_cycles = float(latest.charge_cycles)
        if latest.internal_resistance_mohm is not None:
            state.internal_resistance_mohm = float(latest.internal_resistance_mohm)
            # init_resistance_mohm intentionally left at the spec nominal:
            # resistance_excess (and the voltage sag) is measured against
            # nominal, so re-baselining here would cause a discontinuity.
        if latest.voltage_v is not None:
            state.voltage_v = float(latest.voltage_v)
        state.mileage = max(float(start_mileage), float(latest.mileage))
        state.tick_index = reading_count

    reading = state.next_reading(vehicle_id, component_id)

    monotonic_violations = []
    if latest is not None:
        if latest.mileage is not None:
            from app.schemas.tire import validate_mileage_monotonic

            monotonic_violations.extend(validate_mileage_monotonic(
                reading["mileage"], float(latest.mileage)
            ))
        if latest.charge_cycles is not None:
            from app.schemas.battery import validate_charge_cycles_monotonic

            monotonic_violations.extend(validate_charge_cycles_monotonic(
                reading["charge_cycles"], float(latest.charge_cycles)
            ))
    if monotonic_violations:
        raise HTTPException(
            status_code=500,
            detail=f"Battery simulation produced non-monotonic counters: {monotonic_violations}",
        )

    db_reading = SensorReading(
        vehicle_id=vehicle_id,
        component_id=component_id,
        state_of_charge_pct=reading["state_of_charge_pct"],
        battery_temperature_c=reading["battery_temperature_c"],
        charge_cycles=reading["charge_cycles"],
        internal_resistance_mohm=reading["internal_resistance_mohm"],
        voltage_v=reading["voltage_v"],
        temperature=None,
        thickness=None,
        braking_frequency=None,
        tread_depth_mm=None,
        tire_pressure_psi=None,
        tire_temperature_c=None,
        alignment_status=None,
        oil_temperature_c=None,
        oil_viscosity_cst=None,
        oil_pressure_bar=None,
        oil_contamination_pct=None,
        engine_hours=None,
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
        "state_of_charge_pct": reading["state_of_charge_pct"],
        "battery_temperature_c": reading["battery_temperature_c"],
        "charge_cycles": reading["charge_cycles"],
        "internal_resistance_mohm": reading["internal_resistance_mohm"],
        "voltage_v": reading["voltage_v"],
        "mileage": db_reading.mileage,
        "timestamp": db_reading.timestamp.isoformat() if db_reading.timestamp else None,
        "reading_count": new_count,
        # has_enough_for_lstm is Brake Pad LSTM-specific and always False for
        # batteries; use meets_minimum_readings for the component-agnostic gate.
        "has_enough_for_lstm": False,
        "meets_minimum_readings": new_count >= spec_meta.min_readings,
        "min_readings_required": spec_meta.min_readings,
        "profile": profile,
        "scenario": scenario,
    }
