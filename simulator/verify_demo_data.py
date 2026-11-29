"""Verify the SmartFleet demo dataset.

Checks that the database contains exactly the 4 approved demo vehicles and
their associated Brake Pad data, without modifying anything.

Usage:
  python simulator/verify_demo_data.py
  python simulator/verify_demo_data.py --min-readings 30
"""

import argparse
import os
import sys

from dotenv import load_dotenv
from sqlalchemy import func

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

sys.path.insert(0, os.path.join(PROJECT_ROOT, "backend"))
from app.database.database import SessionLocal
from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.digital_twin import DigitalTwinState
from app.models.uncertainty import RULUncertainty
from app.models.failure_probability import FailureProbability
from app.models.health_assessment import HealthAssessment
from app.models.maintenance_recommendation import MaintenanceRecommendation

EXPECTED_VEHICLES = ["LIVE-FLEET-01", "LIVE-FLEET-02", "LIVE-FLEET-03", "LIVE-FLEET-04"]
LEGACY_PREFIXES = ("CAR-", "SIM-FLEET-")


def fail(message):
    print(f"FAIL: {message}")
    return False


def main():
    parser = argparse.ArgumentParser(description="Verify SmartFleet demo data")
    parser.add_argument("--min-readings", type=int, default=30,
                        help="Minimum sensor readings per vehicle (default: 30)")
    args = parser.parse_args()

    db = SessionLocal()
    ok = True
    try:
        vehicles = db.query(Vehicle).order_by(Vehicle.id).all()
        vehicle_ids = [v.vehicle_id for v in vehicles]

        print("Vehicle check")
        if len(vehicles) != 4:
            ok = fail(f"Expected exactly 4 vehicles, found {len(vehicles)}")
        if vehicle_ids != EXPECTED_VEHICLES:
            ok = fail(f"Expected vehicles {EXPECTED_VEHICLES}, found {vehicle_ids}")

        legacy = [v.vehicle_id for v in vehicles if v.vehicle_id.startswith(LEGACY_PREFIXES)]
        if legacy:
            ok = fail(f"Legacy vehicles still present: {legacy}")

        components = db.query(Component).all()
        if len(components) != 4:
            ok = fail(f"Expected exactly 4 components, found {len(components)}")

        components_by_vehicle = {}
        for component in components:
            if component.component_type != "Brake Pad":
                ok = fail(f"Component {component.id} is not a Brake Pad: {component.component_type}")
            components_by_vehicle.setdefault(component.vehicle_id, []).append(component)

        for vehicle in vehicles:
            comps = components_by_vehicle.get(vehicle.id, [])
            if len(comps) != 1:
                ok = fail(f"Vehicle {vehicle.vehicle_id} has {len(comps)} components; expected 1")

        print("Reading count check")
        for vehicle in vehicles:
            component = components_by_vehicle[vehicle.id][0]
            count = (
                db.query(SensorReading)
                .filter(SensorReading.vehicle_id == vehicle.id,
                        SensorReading.component_id == component.id)
                .count()
            )
            if count < args.min_readings:
                ok = fail(f"{vehicle.vehicle_id}: {count} readings, expected at least {args.min_readings}")
            else:
                print(f"  {vehicle.vehicle_id}: {count} readings")

        print("Association and downstream checks")
        for vehicle in vehicles:
            component = components_by_vehicle[vehicle.id][0]
            vid, cid = vehicle.id, component.id

            twin_count = db.query(DigitalTwinState).filter(
                DigitalTwinState.vehicle_id == vid,
                DigitalTwinState.component_id == cid).count()
            if twin_count < 1:
                ok = fail(f"{vehicle.vehicle_id}: missing Digital Twin state")
            else:
                print(f"  {vehicle.vehicle_id}: Digital Twin OK ({twin_count})")

            unc_count = db.query(RULUncertainty).filter(
                RULUncertainty.vehicle_id == vid,
                RULUncertainty.component_id == cid).count()
            if unc_count < 1:
                ok = fail(f"{vehicle.vehicle_id}: missing RUL uncertainty")
            else:
                print(f"  {vehicle.vehicle_id}: RUL uncertainty OK ({unc_count})")

            fp_count = db.query(FailureProbability).filter(
                FailureProbability.vehicle_id == vid,
                FailureProbability.component_id == cid).count()
            if fp_count < 1:
                ok = fail(f"{vehicle.vehicle_id}: missing failure probability")
            else:
                print(f"  {vehicle.vehicle_id}: Failure probability OK ({fp_count})")

            ha_count = db.query(HealthAssessment).filter(
                HealthAssessment.vehicle_id == vid,
                HealthAssessment.component_id == cid).count()
            if ha_count < 1:
                ok = fail(f"{vehicle.vehicle_id}: missing health assessment")
            else:
                print(f"  {vehicle.vehicle_id}: Health assessment OK ({ha_count})")

            mr_count = db.query(MaintenanceRecommendation).filter(
                MaintenanceRecommendation.vehicle_id == vid,
                MaintenanceRecommendation.component_id == cid).count()
            if mr_count < 1:
                ok = fail(f"{vehicle.vehicle_id}: missing maintenance recommendation")
            else:
                print(f"  {vehicle.vehicle_id}: Maintenance recommendation OK ({mr_count})")

        # Cross-check that all child rows belong to the 4 demo vehicles/components.
        demo_vehicle_ids = {v.id for v in vehicles}
        demo_component_ids = {c.id for c in components}
        for model, name in ((SensorReading, "sensor_reading"),
                            (DigitalTwinState, "digital_twin_states")):
            bad = db.query(model).filter(
                ~model.vehicle_id.in_(demo_vehicle_ids)).count()
            if bad:
                ok = fail(f"{name}: {bad} rows reference non-demo vehicles")

        print("\nVerification:", "PASSED" if ok else "FAILED")
    finally:
        db.close()

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
