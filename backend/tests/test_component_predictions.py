"""Tests for additive Tire / Engine Oil / Battery prediction endpoint.

Uses an isolated in-memory SQLite database; never touches the development DB.
No persistence table assumptions are made for the new endpoint.
"""

import os
import sys
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.database.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.component import Component  # noqa: E402
from app.models.sensor_reading import SensorReading  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402
from app.services.component_prediction_service import predict_component_analytics  # noqa: E402


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _seed_component(db, component_type: str, *, serial: str = "SN-1", vehicle=None):
    if vehicle is None:
        vehicle = Vehicle(
            vehicle_id=f"V-{serial}",
            vehicle_model="Test",
            manufacture_year=2024,
            mileage=0.0,
        )
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
    component = Component(
        vehicle_id=vehicle.id,
        component_type=component_type,
        component_serial_number=serial,
    )
    db.add(component)
    db.commit()
    db.refresh(component)
    return vehicle, component


def _add_tire_readings(db, vehicle, component, n=12):
    base = datetime(2026, 1, 1)
    for i in range(n):
        db.add(
            SensorReading(
                vehicle_id=vehicle.id,
                component_id=component.id,
                timestamp=base + timedelta(hours=i),
                mileage=1000.0 + i * 10.0,
                tread_depth_mm=8.0 - i * 0.05,
                tire_pressure_psi=32.0,
                tire_temperature_c=25.0,
                alignment_status="OK",
            )
        )
    db.commit()


def _add_oil_readings(db, vehicle, component, n=12):
    base = datetime(2026, 1, 1)
    for i in range(n):
        db.add(
            SensorReading(
                vehicle_id=vehicle.id,
                component_id=component.id,
                timestamp=base + timedelta(hours=i),
                mileage=5000.0 + i * 10.0,
                oil_temperature_c=95.0,
                oil_viscosity_cst=11.5 - i * 0.02,
                oil_pressure_bar=4.0,
                oil_contamination_pct=1.0 + i * 0.2,
                engine_hours=100.0 + i,
            )
        )
    db.commit()


def _add_battery_readings(db, vehicle, component, n=12):
    base = datetime(2026, 1, 1)
    for i in range(n):
        db.add(
            SensorReading(
                vehicle_id=vehicle.id,
                component_id=component.id,
                timestamp=base + timedelta(hours=i),
                mileage=10000.0 + i * 10.0,
                state_of_charge_pct=80.0,
                battery_temperature_c=25.0,
                charge_cycles=100.0 + i * 0.2,
                internal_resistance_mohm=45.0 + i * 0.5,
                voltage_v=390.0,
            )
        )
    db.commit()


def test_tire_service_returns_km_prediction_and_interval(db_session):
    db = db_session
    vehicle, component = _seed_component(db, "Tire")
    _add_tire_readings(db, vehicle, component)
    result = predict_component_analytics(db, vehicle.id, component.id)
    assert result["component_type"] == "Tire"
    assert result["status"] == "ok"
    assert result["prediction_available"] is True
    assert result["unit"] == "km"
    assert result["prediction_value"] == pytest.approx(1170.0, abs=2.0)
    assert result["interval"]["method"] == "moving_block_residual_bootstrap_rul"
    assert result["data_provenance"] == "persisted_vehicle_telemetry"
    assert result["uses_generated_training_data"] is False


def test_oil_service_returns_engine_hours_prediction(db_session):
    db = db_session
    vehicle, component = _seed_component(db, "Engine Oil")
    _add_oil_readings(db, vehicle, component)
    result = predict_component_analytics(db, vehicle.id, component.id)
    assert result["component_type"] == "Engine Oil"
    assert result["prediction_available"] is True
    assert result["unit"] == "engine_hours"
    assert result["prediction_value"] == pytest.approx(24.0, abs=0.5)
    assert result["interval"]["lower"] <= result["prediction_value"] <= result["interval"]["upper"]


def test_battery_service_returns_cycle_prediction_and_resistance_health_indicator(db_session):
    db = db_session
    vehicle, component = _seed_component(db, "Battery")
    _add_battery_readings(db, vehicle, component)
    result = predict_component_analytics(db, vehicle.id, component.id)
    assert result["component_type"] == "Battery"
    assert result["prediction_available"] is True
    assert result["unit"] == "charge_cycles"
    assert result["prediction_value"] == pytest.approx(11.8, abs=0.2)
    assert result["details"]["health_indicator"]["name"] == "resistance_health_indicator_pct"
    assert result["details"]["health_indicator"]["capacity_soh_available"] is False


def test_no_persisted_telemetry_returns_insufficient_not_fabricated(db_session):
    db = db_session
    vehicle, component = _seed_component(db, "Tire")
    result = predict_component_analytics(db, vehicle.id, component.id)
    assert result["status"] == "insufficient_data"
    assert result["prediction_available"] is False
    assert result["prediction_value"] is None
    assert result["interval"] is None
    assert "insufficient_readings" in result["reasons"]


def test_endpoint_routing_guards_and_insufficient_response(db_session):
    db = db_session
    vehicle, tire = _seed_component(db, "Tire", serial="SN-TIRE")
    _, brake = _seed_component(db, "Brake Pad", serial="SN-BRAKE", vehicle=vehicle)
    _add_tire_readings(db, vehicle, tire)

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)

        ok = client.post(f"/component-predictions/{vehicle.id}/{tire.id}")
        assert ok.status_code == 200
        body = ok.json()
        assert body["prediction_available"] is True
        assert body["unit"] == "km"

        # Brake Pad rejected by the new endpoint; existing Brake pipeline untouched.
        brake_resp = client.post(f"/component-predictions/{vehicle.id}/{brake.id}")
        assert brake_resp.status_code == 422

        # Existing Brake Pad endpoint still rejects Tire.
        existing = client.post(f"/predict-rul/{vehicle.id}/{tire.id}")
        assert existing.status_code == 422

        # Unknown component -> 404.
        missing = client.post(f"/component-predictions/{vehicle.id}/99999")
        assert missing.status_code == 404

        # Wrong vehicle association -> 422 / unknown vehicle -> 404.
        vehicle2 = Vehicle(
            vehicle_id="V-2", vehicle_model="Other", manufacture_year=2024, mileage=0.0
        )
        db.add(vehicle2)
        db.commit()
        db.refresh(vehicle2)
        mismatch = client.post(f"/component-predictions/99999/{tire.id}")
        assert mismatch.status_code == 404
        mismatch_vehicle = client.post(f"/component-predictions/{vehicle2.id}/{tire.id}")
        assert mismatch_vehicle.status_code == 422
        assert "does not belong" in mismatch_vehicle.json()["detail"]

        # A second Tire component with no telemetry -> structured 200 insufficient.
        other = Component(
            vehicle_id=vehicle.id, component_type="Tire", component_serial_number="SN-TIRE-2"
        )
        db.add(other)
        db.commit()
        db.refresh(other)
        empty = client.post(f"/component-predictions/{vehicle.id}/{other.id}")
        assert empty.status_code == 200
        assert empty.json()["status"] == "insufficient_data"
        assert empty.json()["prediction_value"] is None
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_persisted_brake_get_endpoints_guard_component_type(db_session):
    db = db_session
    vehicle, brake = _seed_component(db, "Brake Pad", serial="SN-GET-BRAKE")
    _, tire = _seed_component(db, "Tire", serial="SN-GET-TIRE", vehicle=vehicle)
    _, oil = _seed_component(db, "Engine Oil", serial="SN-GET-OIL", vehicle=vehicle)
    _, battery = _seed_component(db, "Battery", serial="SN-GET-BATTERY", vehicle=vehicle)
    vehicle2 = Vehicle(
        vehicle_id="V-GET-2", vehicle_model="Other", manufacture_year=2024, mileage=0.0
    )
    db.add(vehicle2)
    db.commit()
    db.refresh(vehicle2)

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        for path in ("rul-uncertainty", "failure-probability"):
            ok = client.get(f"/{path}/{vehicle.id}/{brake.id}")
            assert ok.status_code == 200
            assert ok.json() == []

            for non_brake in (tire, oil, battery):
                rejected = client.get(f"/{path}/{vehicle.id}/{non_brake.id}")
                assert rejected.status_code == 422
                assert "not Brake Pad" in rejected.json()["detail"]

            unknown_vehicle = client.get(f"/{path}/99999/{brake.id}")
            assert unknown_vehicle.status_code == 404
            unknown_component = client.get(f"/{path}/{vehicle.id}/99999")
            assert unknown_component.status_code == 404
            mismatch = client.get(f"/{path}/{vehicle2.id}/{brake.id}")
            assert mismatch.status_code == 422
            assert "does not belong" in mismatch.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_db, None)
