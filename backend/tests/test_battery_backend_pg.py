"""Phase 4 Stage 4: Battery backend integration (ingestion, dispatch,
persistence, restoration, isolation).

Isolation: all PostgreSQL work happens in an isolated schema
(``battery_phase4_backend``) inside the database named by ``TEST_PG_DSN``.
The development database is never touched. Skipped entirely when
``TEST_PG_DSN`` is unavailable.

Run:
    TEST_PG_DSN="dbname=smartfleet_test user=..." \
        venv/bin/python -m pytest backend/tests/test_battery_backend_pg.py -v
"""

import os
import sys

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

DSN = os.getenv("TEST_PG_DSN", "")
SCHEMA = "battery_phase4_backend"

needs_pg = pytest.mark.skipif(
    not DSN, reason="TEST_PG_DSN not configured; skipping PG integration tests."
)

import psycopg2  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database.database import Base  # noqa: E402
from app.models.component import Component  # noqa: E402
from app.models.sensor_reading import SensorReading  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402

import app.main as api  # noqa: E402
from app.schemas.battery import (  # noqa: E402
    validate_battery_reading,
    validate_charge_cycles_monotonic,
)
from app.schemas.sensor_reading import SensorReadingCreate  # noqa: E402
from app.services import simulator_service as sim_svc  # noqa: E402
from backend.migrate_battery_columns import main as run_migration  # noqa: E402


VALID = dict(
    state_of_charge_pct=80.0,
    battery_temperature_c=25.0,
    charge_cycles=12.5,
    internal_resistance_mohm=45.0,
    voltage_v=380.0,
    mileage=1000.0,
)


def _payload(v_id, c_id, **over):
    data = dict(VALID)
    data.update(over)
    return SensorReadingCreate(vehicle_id=v_id, component_id=c_id, **data)


@pytest.fixture()
def pg(tmp_path):
    if not DSN:
        pytest.skip("TEST_PG_DSN not configured; skipping PG integration tests.")
    admin = psycopg2.connect(DSN)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;')
        cur.execute(f'CREATE SCHEMA "{SCHEMA}";')
    admin.close()

    engine = create_engine(
        "postgresql+psycopg2://",
        creator=lambda: psycopg2.connect(DSN, options=f"-csearch_path={SCHEMA}"),
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    db = session_factory()

    dump = tmp_path / "pre_migration.dump"
    dump.write_text("fake-but-nonempty-backup")
    assert run_migration(["--dsn", DSN, "--backup-dump", str(dump),
                          "--schema", SCHEMA]) == 0
    yield {"db": db, "engine": engine, "dump": str(dump)}

    db.close()
    admin = psycopg2.connect(DSN)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;')
    admin.close()


def _vehicle(db, vid, **kw):
    v = Vehicle(vehicle_id=vid, vehicle_model="M",
                manufacture_year=2022, mileage=0.0, **kw)
    db.add(v)
    db.commit()
    return v


def _component(db, vehicle_id, ctype, serial):
    c = Component(vehicle_id=vehicle_id, component_type=ctype,
                  component_serial_number=serial)
    db.add(c)
    db.commit()
    return c


@pytest.fixture()
def batt_pair(pg):
    """One vehicle with two Battery components at different states/counts."""
    db = pg["db"]
    v = _vehicle(db, "PG-BAT")
    c1 = _component(db, v.id, "Battery", "PG-BAT-1")
    c2 = _component(db, v.id, "Battery", "PG-BAT-2")
    sim_svc._load_config = lambda: {
        "PG-BAT": {"vehicle_id": "PG-BAT", "profile": "moderate",
                   "start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
                   "start_mileage_km": 0.0},
    }
    return pg, v, c1, c2


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------

@needs_pg
def test_ingest_valid_battery(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-B1")
    c = _component(db, v.id, "Battery", "PG-BAT-1")
    res = api.create_sensor_reading(_payload(v.id, c.id), db=db)
    assert res["message"] == "Sensor reading stored successfully"
    row = db.query(SensorReading).filter(
        SensorReading.id == res["reading_id"]).one()
    assert float(row.state_of_charge_pct) == 80.0
    assert float(row.battery_temperature_c) == 25.0
    assert float(row.charge_cycles) == 12.5
    assert float(row.internal_resistance_mohm) == 45.0
    assert float(row.voltage_v) == 380.0
    assert float(row.mileage) == 1000.0
    for carrier in ("temperature", "thickness", "braking_frequency",
                    "tread_depth_mm", "tire_pressure_psi",
                    "tire_temperature_c", "alignment_status",
                    "oil_temperature_c", "oil_viscosity_cst",
                    "oil_pressure_bar", "oil_contamination_pct",
                    "engine_hours"):
        assert getattr(row, carrier) is None


@needs_pg
def test_ingest_missing_and_range(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-B2")
    c = _component(db, v.id, "Battery", "PG-BAT-2")
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(_payload(v.id, c.id, state_of_charge_pct=None), db=db)
    assert exc.value.status_code == 422
    assert "missing:state_of_charge_pct" in str(exc.value.detail)
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(_payload(v.id, c.id, voltage_v=-1.0), db=db)
    assert exc.value.status_code == 422
    assert "negative:voltage_v" in str(exc.value.detail)
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(_payload(v.id, c.id, internal_resistance_mohm=0.0), db=db)
    assert exc.value.status_code == 422
    assert "non_positive:internal_resistance_mohm" in str(exc.value.detail)


@needs_pg
def test_ingest_zero_values_accepted(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-B3")
    c = _component(db, v.id, "Battery", "PG-BAT-3")
    res = api.create_sensor_reading(_payload(
        v.id, c.id, state_of_charge_pct=0.0, charge_cycles=0.0,
        voltage_v=0.0, mileage=0.0), db=db)
    assert "reading_id" in res


@needs_pg
def test_ingest_rejects_all_foreign_fields(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-B4")
    c = _component(db, v.id, "Battery", "PG-BAT-4")
    foreign = {"temperature": 70.0, "thickness": 9.0,
               "braking_frequency": 10, "tread_depth_mm": 6.0,
               "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0,
               "alignment_status": "OK", "oil_temperature_c": 95.0,
               "oil_viscosity_cst": 11.5, "oil_pressure_bar": 4.0,
               "oil_contamination_pct": 5.0, "engine_hours": 100.0}
    for field, value in foreign.items():
        with pytest.raises(HTTPException) as exc:
            api.create_sensor_reading(_payload(v.id, c.id, **{field: value}), db=db)
        assert exc.value.status_code == 422, field
        assert f"unexpected_field_for_battery:{field}" in str(exc.value.detail), field


@needs_pg
def test_ingest_monotonicity(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-B5")
    c = _component(db, v.id, "Battery", "PG-BAT-5")
    api.create_sensor_reading(_payload(v.id, c.id, charge_cycles=5.0, mileage=100.0), db=db)
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(_payload(v.id, c.id, charge_cycles=4.9, mileage=101.0), db=db)
    assert exc.value.status_code == 422
    assert "decreasing_charge_cycles" in str(exc.value.detail)
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(_payload(v.id, c.id, charge_cycles=5.0, mileage=99.0), db=db)
    assert exc.value.status_code == 422
    assert "decreasing_mileage" in str(exc.value.detail)
    # Equal values accepted.
    api.create_sensor_reading(_payload(v.id, c.id, charge_cycles=5.0, mileage=100.0), db=db)


def test_nonfinite_and_bool_rejected_at_schema_level():
    for field, bad in [("state_of_charge_pct", float("nan")),
                       ("battery_temperature_c", float("inf")),
                       ("charge_cycles", float("-inf")),
                       ("internal_resistance_mohm", True),
                       ("voltage_v", float("nan")),
                       ("mileage", False)]:
        data = dict(VALID)
        data[field] = bad
        cleaned, errs = validate_battery_reading(data)
        assert cleaned is None and errs != [], field
    assert validate_charge_cycles_monotonic(1.0, None) == []
    assert validate_charge_cycles_monotonic(float("nan"), 1.0) == [
        "invalid:charge_cycles_for_monotonicity_check"]


# ---------------------------------------------------------------------------
# Dispatch, isolation, persistence, restoration
# ---------------------------------------------------------------------------

@needs_pg
def test_dispatch_and_ownership(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-D1")
    c = _component(db, v.id, "Battery", "PG-BD-1")
    v2 = _vehicle(db, "PG-D2")
    sim_svc._load_config = lambda: {
        "PG-D1": {"vehicle_id": "PG-D1", "profile": "moderate",
                  "start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
                  "start_mileage_km": 0.0},
    }
    out = sim_svc.run_simulation_tick(db, v.id, c.id, profile="moderate",
                                      scenario="normal", seed=7)
    assert out["vehicle_id"] == v.id and out["component_id"] == c.id
    assert out["has_enough_for_lstm"] is False
    assert out["meets_minimum_readings"] is False
    assert out["min_readings_required"] == 10
    assert set(out) >= {"state_of_charge_pct", "battery_temperature_c",
                        "charge_cycles", "internal_resistance_mohm",
                        "voltage_v", "mileage", "reading_id"}
    assert not any(k in out for k in ("temperature", "thickness",
                                      "tread_depth_mm", "oil_temperature_c",
                                      "engine_hours"))
    # Mismatched vehicle/component rejected.
    with pytest.raises(HTTPException) as exc:
        sim_svc.run_simulation_tick(db, v2.id, c.id, profile="moderate",
                                    scenario="normal", seed=7)
    assert exc.value.status_code == 422
    # Missing component rejected.
    with pytest.raises(HTTPException) as exc:
        sim_svc.run_simulation_tick(db, v.id, 999999, profile="moderate",
                                    scenario="normal", seed=7)
    assert exc.value.status_code == 404


@needs_pg
def test_two_batteries_same_vehicle_isolated(batt_pair):
    pg, v, c1, c2 = batt_pair
    db = pg["db"]
    # Different initial states and reading counts per component.
    api.create_sensor_reading(_payload(v.id, c1.id, state_of_charge_pct=90.0,
                                       charge_cycles=10.0, mileage=500.0,
                                       internal_resistance_mohm=50.0,
                                       battery_temperature_c=30.0,
                                       voltage_v=400.0), db=db)
    api.create_sensor_reading(_payload(v.id, c1.id, state_of_charge_pct=89.0,
                                       charge_cycles=10.5, mileage=510.0,
                                       internal_resistance_mohm=50.5,
                                       battery_temperature_c=31.0,
                                       voltage_v=399.0), db=db)
    api.create_sensor_reading(_payload(v.id, c2.id, state_of_charge_pct=40.0,
                                       charge_cycles=1.0, mileage=50.0,
                                       internal_resistance_mohm=46.0,
                                       battery_temperature_c=28.0,
                                       voltage_v=350.0), db=db)

    out1 = sim_svc.run_simulation_tick(db, v.id, c1.id, profile="moderate",
                                       scenario="normal", seed=7)
    out2 = sim_svc.run_simulation_tick(db, v.id, c2.id, profile="moderate",
                                       scenario="normal", seed=7)
    # Independent restoration: c1 continues from SoC ~89, c2 from ~40.
    assert out1["state_of_charge_pct"] < 89.0
    assert out2["state_of_charge_pct"] < 40.0
    assert abs(out1["state_of_charge_pct"] - out2["state_of_charge_pct"]) > 20.0
    # Independent EFC and mileage.
    assert out1["charge_cycles"] >= 10.5 - 1e-9
    assert 1.0 - 1e-9 <= out2["charge_cycles"] < 10.0
    assert out1["mileage"] >= 510.0 - 1e-9
    assert 50.0 - 1e-9 <= out2["mileage"] < 510.0
    # Counts are per-component: c1 now has 3 readings, c2 has 2.
    assert out1["reading_count"] == 3
    assert out2["reading_count"] == 2


@needs_pg
def test_restart_matches_uninterrupted(batt_pair):
    pg, v, c1, _ = batt_pair
    db = pg["db"]
    first = sim_svc.run_simulation_tick(db, v.id, c1.id, profile="moderate",
                                        scenario="normal", seed=11)
    second = sim_svc.run_simulation_tick(db, v.id, c1.id, profile="moderate",
                                         scenario="normal", seed=11)
    assert second["reading_count"] == 2
    assert second["charge_cycles"] >= first["charge_cycles"] - 1e-9
    assert second["mileage"] >= first["mileage"] - 1e-9
    # Deterministic: identical persisted state + seed reproduces the tick.
    row2 = db.query(SensorReading).filter(
        SensorReading.id == second["reading_id"]).one()
    db.delete(row2)
    db.commit()
    repeat = sim_svc.run_simulation_tick(db, v.id, c1.id, profile="moderate",
                                         scenario="normal", seed=11)
    for key in ("state_of_charge_pct", "battery_temperature_c",
                "charge_cycles", "internal_resistance_mohm",
                "voltage_v", "mileage"):
        assert repeat[key] == second[key], key


@needs_pg
def test_missing_mileage_errors(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-M1")
    c = _component(db, v.id, "Battery", "PG-BM-1")
    sim_svc._load_config = lambda: {
        "PG-M1": {"vehicle_id": "PG-M1", "profile": "moderate",
                  "start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
                  "start_mileage_km": 0.0},
    }
    db.add(SensorReading(vehicle_id=v.id, component_id=c.id,
                         state_of_charge_pct=80.0,
                         battery_temperature_c=25.0, charge_cycles=1.0,
                         internal_resistance_mohm=45.0, voltage_v=380.0,
                         mileage=None))
    db.commit()
    with pytest.raises(HTTPException) as exc:
        sim_svc.run_simulation_tick(db, v.id, c.id, profile="moderate",
                                    scenario="normal", seed=7)
    assert exc.value.status_code == 422


@needs_pg
def test_guards_reject_battery_and_others_untouched(pg):
    db = pg["db"]
    v = _vehicle(db, "PG-G1")
    c_batt = _component(db, v.id, "Battery", "PG-GB-1")
    c_brake = _component(db, v.id, "Brake Pad", "PG-GB-2")
    # Battery is now supported by the generalized Digital Twin update. With no
    # telemetry yet it appends an honest INSUFFICIENT_DATA state (NULL values).
    twin = api.update_digital_twin(
        vehicle_id=v.id, component_id=c_batt.id, db=db)
    assert twin["digital_twin"]["component_type"] == "Battery"
    assert twin["digital_twin"]["health_score"] is None
    assert twin["digital_twin"]["degradation_rate"] is None
    assert twin["digital_twin"]["status"] == "INSUFFICIENT_DATA"
    # Brake ingestion still ignores battery fields and works as before.
    res = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v.id, component_id=c_brake.id, temperature=70.0,
        thickness=9.0, braking_frequency=10, mileage=5.0,
        state_of_charge_pct=80.0), db=db)
    assert "reading_id" in res
    row = db.query(SensorReading).filter(
        SensorReading.id == res["reading_id"]).one()
    assert float(row.thickness) == 9.0
    assert row.state_of_charge_pct is None
    # Battery rows never carry other components' columns.
    api.create_sensor_reading(_payload(v.id, c_batt.id), db=db)
    brow = db.query(SensorReading).filter(
        SensorReading.component_id == c_batt.id).one()
    for carrier in ("temperature", "thickness", "braking_frequency",
                    "tread_depth_mm", "tire_pressure_psi",
                    "tire_temperature_c", "alignment_status",
                    "oil_temperature_c", "oil_viscosity_cst",
                    "oil_pressure_bar", "oil_contamination_pct",
                    "engine_hours"):
        assert getattr(brow, carrier) is None
