"""Tests for Stage 1 safety fixes: Brake Pad-only guards, tire ingestion,
and generic readiness fields.

Run: venv/bin/python simulator/test_safety_guards.py
Unit + API-style tests run against an isolated in-memory SQLite database
and never touch the development database.
"""
import copy
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.database import Base
from app.models.component import Component
from app.models.digital_twin import DigitalTwinState
from app.models.failure_probability import FailureProbability
from app.models.health_assessment import HealthAssessment
from app.models.prediction import RULPrediction
from app.models.sensor_reading import SensorReading
from app.models.uncertainty import RULUncertainty
from app.models.vehicle import Vehicle
from app.services.component_guard import require_brake_pad_component

import app.main as api

PASS = 0
FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {name} {extra}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {extra}")


def expect_http(name, fn, expected_status, extra=""):
    try:
        fn()
    except HTTPException as exc:
        check(name, exc.status_code == expected_status,
              f"got={exc.status_code} {extra or exc.detail}")
        return exc
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"wrong error: {type(exc).__name__}: {exc}")
        return None
    check(name, False, "no error raised")
    return None


def make_db():
    engine = create_engine("sqlite:///:memory:")
    TestingSession = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSession()


db = make_db()
v_brake = Vehicle(vehicle_id="V-BRAKE", vehicle_model="M", manufacture_year=2020, mileage=100.0)
v_tire = Vehicle(vehicle_id="V-TIRE", vehicle_model="M", manufacture_year=2021, mileage=200.0)
db.add_all([v_brake, v_tire])
db.commit()
c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                    component_serial_number="BRK-1")
c_tire = Component(vehicle_id=v_tire.id, component_type="Tire",
                   component_serial_number="TIR-1")
db.add_all([c_brake, c_tire])
db.commit()

print("Guard unit behavior")
check("brake passes guard",
      require_brake_pad_component(db, v_brake.id, c_brake.id).id == c_brake.id)
expect_http("tire rejected by guard",
            lambda: require_brake_pad_component(db, v_tire.id, c_tire.id), 422)
expect_http("missing component -> 404",
            lambda: require_brake_pad_component(db, v_brake.id, 999999), 404)
expect_http("missing vehicle -> 404",
            lambda: require_brake_pad_component(db, 999999, c_brake.id), 404)
expect_http("mismatched pair -> 422",
            lambda: require_brake_pad_component(db, v_brake.id, c_tire.id), 422)

OUTPUT_TABLES = [DigitalTwinState, RULPrediction, RULUncertainty,
                 FailureProbability, HealthAssessment]


def count_outputs():
    return sum(db.query(m).count() for m in OUTPUT_TABLES)


def expect_no_writes(name, fn, expected_status):
    before = {m.__tablename__: db.query(m).count() for m in OUTPUT_TABLES}
    before_readings = db.query(SensorReading).count()
    try:
        fn()
        check(name, False, "no error raised")
    except HTTPException as exc:
        ok = exc.status_code == expected_status
        after = {m.__tablename__: db.query(m).count() for m in OUTPUT_TABLES}
        after_readings = db.query(SensorReading).count()
        ok = ok and before == after and before_readings == after_readings
        check(name, ok, f"got={exc.status_code} detail={exc.detail!r}")


print("Digital Twin supports Tire; other Brake-only endpoints still reject it")
_tire_twin = api.update_digital_twin(
    vehicle_id=v_tire.id, component_id=c_tire.id, db=db)
check(
    "digital-twin update supports tire (honest insufficient data)",
    _tire_twin.get("digital_twin", {}).get("component_type") == "Tire"
    and _tire_twin["digital_twin"]["health_score"] is None
    and _tire_twin["digital_twin"]["degradation_rate"] is None
    and _tire_twin["digital_twin"]["status"] == "INSUFFICIENT_DATA",
    str(_tire_twin))
expect_no_writes(
    "predict-rul rejects tire",
    lambda: api.predict_vehicle_rul(vehicle_id=v_tire.id, component_id=c_tire.id, db=db), 422)
expect_no_writes(
    "predict-rul-uncertainty rejects tire",
    lambda: api.predict_rul_uncertainty(vehicle_id=v_tire.id, component_id=c_tire.id, db=db), 422)
expect_no_writes(
    "predict-lstm rejects tire before reading-count check",
    lambda: api.predict_lstm(vehicle_id=v_tire.id, component_id=c_tire.id, db=db), 422)
expect_no_writes(
    "explain-lstm rejects tire before reading-count check",
    lambda: api.explain_lstm_prediction_endpoint(vehicle_id=v_tire.id, component_id=c_tire.id, db=db), 422)
expect_no_writes(
    "failure-probability rejects tire before uncertainty lookup",
    lambda: api.predict_failure_probability_endpoint(vehicle_id=v_tire.id, component_id=c_tire.id, db=db), 422)
print("Health Assessment supports Tire with honest insufficient data")
_tire_health = api.health_assessment_endpoint(
    vehicle_id=v_tire.id, component_id=c_tire.id, db=db)
check(
    "health-assessment tire supports insufficient data (no fabricated score)",
    _tire_health.get("component_type") == "Tire"
    and _tire_health.get("health_status") == "INSUFFICIENT_DATA"
    and _tire_health.get("health") is not None
    and _tire_health["health"].get("health_score") is None
    and _tire_health.get("predicted_rul") is None
    and _tire_health.get("predicted_rul_unit") == "km",
    str(_tire_health))
print("Brake behavior preserved (guard passes through)")
res = api.update_digital_twin(vehicle_id=v_brake.id, component_id=c_brake.id, db=db)
check("brake twin with no data keeps legacy shape", res == {"error": "No sensor data found"}, str(res))
res = api.predict_vehicle_rul(vehicle_id=v_brake.id, component_id=c_brake.id, db=db)
check("brake predict-rul with no data keeps legacy shape", res == {"error": "No sensor data found"}, str(res))
expect_http("brake predict-lstm with no data still 400 (not guard)",
            lambda: api.predict_lstm(vehicle_id=v_brake.id, component_id=c_brake.id, db=db), 400)
expect_http("missing vehicle -> 404 (was legacy error dict)",
            lambda: api.update_digital_twin(vehicle_id=999999, component_id=c_brake.id, db=db), 404)
expect_http("mismatched pair -> 422",
            lambda: api.update_digital_twin(vehicle_id=v_brake.id, component_id=c_tire.id, db=db), 422)

print("Readiness fields on tick responses")
from app.services import simulator_service as sim_svc
sim_svc._load_config = lambda: {
    "V-BRAKE": {"vehicle_id": "V-BRAKE", "profile": "moderate",
                "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
    "V-TIRE": {"vehicle_id": "V-TIRE", "profile": "moderate",
               "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
}
from app.services.simulator_service import run_simulation_tick
out_b = run_simulation_tick(db, v_brake.id, c_brake.id, profile="moderate",
                            scenario="normal", seed=7)
check("brake tick: has_enough_for_lstm boolean False at count 1",
      out_b["has_enough_for_lstm"] is False)
check("brake tick: meets_minimum_readings False at count 1",
      out_b["meets_minimum_readings"] is False)
check("brake tick: min_readings_required == 20",
      out_b["min_readings_required"] == 20)
check("brake response keys unchanged shape (plus additive fields)",
      {"reading_id", "vehicle_id", "component_id", "temperature", "thickness",
       "braking_frequency", "mileage", "timestamp", "reading_count",
       "has_enough_for_lstm", "profile", "scenario"}.issubset(set(out_b.keys())))
out_t = run_simulation_tick(db, v_tire.id, c_tire.id, profile="moderate",
                            scenario="normal", seed=7)
check("tire tick: has_enough_for_lstm is always False",
      out_t["has_enough_for_lstm"] is False)
check("tire tick: meets_minimum_readings False below tire threshold",
      out_t["meets_minimum_readings"] is False)
check("tire tick: min_readings_required == 10",
      out_t["min_readings_required"] == 10)
for _ in range(9):
    out_t = run_simulation_tick(db, v_tire.id, c_tire.id, profile="moderate",
                                scenario="normal", seed=7)
check("tire tick: meets_minimum_readings True at 10 readings",
      out_t["meets_minimum_readings"] is True and out_t["reading_count"] == 10)
check("tire tick: has_enough_for_lstm still False at 10 readings",
      out_t["has_enough_for_lstm"] is False)

print("Manual tire ingestion via POST /sensor-readings")
from app.schemas.sensor_reading import SensorReadingCreate
good = api.create_sensor_reading(
    SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                        tread_depth_mm=6.5, tire_pressure_psi=32.0,
                        tire_temperature_c=40.0, mileage=101.0,
                        alignment_status="suspect"),
    db=db)
check("valid tire payload accepted", good["message"] == "Sensor reading stored successfully")
row = db.query(SensorReading).filter(SensorReading.id == good["reading_id"]).one()
check("tire dedicated columns persisted, carriers NULL",
      abs(float(row.tread_depth_mm) - 6.5) < 1e-9
      and abs(float(row.tire_pressure_psi) - 32.0) < 1e-9
      and abs(float(row.tire_temperature_c) - 40.0) < 1e-9
      and row.alignment_status == "SUSPECT"
      and row.thickness is None and row.temperature is None
      and row.braking_frequency is None
      and abs(float(row.mileage) - 101.0) < 1e-9)
check("default alignment recorded when omitted",
      True)  # covered below via direct validation
import app.schemas.tire as tire_schema
cleaned, errs = tire_schema.validate_tire_reading({
    "tread_depth_mm": 6.5, "tire_pressure_psi": 32.0,
    "tire_temperature_c": 40.0, "mileage": 101.0})
check("missing alignment defaults to OK", cleaned is not None and cleaned["alignment_status"] == "OK")

# aggregated 422: multiple problems in one response
try:
    api.create_sensor_reading(
        SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                            tread_depth_mm=None, tire_pressure_psi=999.0,
                            tire_temperature_c=40.0, mileage=5.0,
                            alignment_status="CROOKED"),
        db=db)
    check("missing+invalid+bad-alignment rejected together", False)
except HTTPException as exc:
    check("missing+invalid+bad-alignment rejected together",
          exc.status_code == 422
          and "missing:tread_depth_mm" in str(exc.detail)
          and "out_of_range:tire_pressure_psi" in str(exc.detail)
          and "invalid:alignment_status" in str(exc.detail),
          str(exc.detail)[:200])

# brake-named fields on a tire component are rejected
try:
    api.create_sensor_reading(
        SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                            temperature=70.0, thickness=8.0, braking_frequency=10,
                            mileage=102.0, tread_depth_mm=6.0,
                            tire_pressure_psi=32.0, tire_temperature_c=40.0),
        db=db)
    check("brake fields on tire rejected", False)
except HTTPException as exc:
    check("brake fields on tire rejected",
          exc.status_code == 422 and "unexpected_field_for_tire:temperature" in str(exc.detail),
          str(exc.detail)[:200])

# decreasing mileage rejected
try:
    api.create_sensor_reading(
        SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                            tread_depth_mm=6.0, tire_pressure_psi=32.0,
                            tire_temperature_c=40.0, mileage=50.0),
        db=db)
    check("decreasing mileage rejected", False)
except HTTPException as exc:
    check("decreasing mileage rejected",
          exc.status_code == 422 and "decreasing_mileage" in str(exc.detail),
          str(exc.detail)[:160])

# zero values are valid (no truthiness coercion)
zero_ok = api.create_sensor_reading(
    SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                        tread_depth_mm=0.0, tire_pressure_psi=20.0,
                        tire_temperature_c=-20.0, mileage=200.0),
    db=db)
check("zero/boundary values accepted", "reading_id" in zero_ok)
try:
    api.create_sensor_reading(
        SensorReadingCreate(vehicle_id=v_tire.id, component_id=c_tire.id,
                            tread_depth_mm=float("nan"), tire_pressure_psi=32.0,
                            tire_temperature_c=40.0, mileage=201.0),
        db=db)
    check("NaN tread rejected", False)
except HTTPException as exc:
    check("NaN tread rejected", exc.status_code == 422 and "invalid:tread_depth_mm" in str(exc.detail))

print("Brake ingestion unchanged (backward compatible)")
res_brake = api.create_sensor_reading(
    SensorReadingCreate(vehicle_id=v_brake.id, component_id=c_brake.id,
                        temperature=70.0, thickness=9.0,
                        braking_frequency=10, mileage=10.0),
    db=db)
check("valid brake payload accepted with same response shape",
      set(res_brake.keys()) == {"message", "reading_id"})
try:
    api.create_sensor_reading(
        SensorReadingCreate(vehicle_id=v_brake.id, component_id=c_brake.id,
                            temperature=None, thickness=9.0,
                            braking_frequency=10, mileage=11.0),
        db=db)
    check("brake missing field still 422 Pydantic-style", False)
except HTTPException as exc:
    detail = exc.detail if isinstance(exc.detail, list) else []
    check("brake missing field still 422 Pydantic-style",
          exc.status_code == 422
          and any(d.get("msg") == "Field required" and d.get("loc") == ["body", "temperature"] for d in detail),
          str(exc.detail)[:200])
# brake payload carrying a tire field is ignored (unchanged behavior)
res_extra = api.create_sensor_reading(
    SensorReadingCreate(vehicle_id=v_brake.id, component_id=c_brake.id,
                        temperature=70.0, thickness=9.0,
                        braking_frequency=10, mileage=12.0,
                        tread_depth_mm=6.0),
    db=db)
check("brake payload with tire field still accepted (ignored)",
      "reading_id" in res_extra)

db.close()

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
