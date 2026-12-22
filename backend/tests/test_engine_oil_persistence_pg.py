"""Phase 3 PostgreSQL integration tests: dedicated Engine Oil columns.

Isolation: all work happens in an isolated PostgreSQL schema
(``oil_phase3_test``) inside the database named by ``TEST_PG_DSN``.
Both the migration (via ``--schema``) and the application connections
(via ``search_path``) target that schema. The development database is
never touched. Skipped entirely when ``TEST_PG_DSN`` is unavailable.

Run:
    TEST_PG_DSN="dbname=smartfleet_test user=..." \
        venv/bin/python -m pytest backend/tests/test_engine_oil_persistence_pg.py -v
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
SCHEMA = "oil_phase3_test"

needs_pg = pytest.mark.skipif(
    not DSN, reason="TEST_PG_DSN not configured; skipping PG integration tests."
)

import psycopg2  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database.database import Base  # noqa: E402
from app.models.component import Component  # noqa: E402
from app.models.sensor_reading import SensorReading  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402

import app.main as api  # noqa: E402
from app.schemas.sensor_reading import SensorReadingCreate  # noqa: E402
from backend.migrate_engine_oil_columns import main as run_migration  # noqa: E402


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
    yield {"db": db, "engine": engine, "dump": str(dump)}

    db.close()
    admin = psycopg2.connect(DSN)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;')
    admin.close()


def _seed_vehicles(db):
    v_brake = Vehicle(vehicle_id="PG-BRAKE", vehicle_model="M",
                      manufacture_year=2020, mileage=100.0)
    v_tire = Vehicle(vehicle_id="PG-TIRE", vehicle_model="M",
                     manufacture_year=2021, mileage=200.0)
    v_oil = Vehicle(vehicle_id="PG-OIL", vehicle_model="M",
                    manufacture_year=2022, mileage=300.0)
    db.add_all([v_brake, v_tire, v_oil])
    db.commit()
    c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                        component_serial_number="PG-BRK-1")
    c_tire = Component(vehicle_id=v_tire.id, component_type="Tire",
                       component_serial_number="PG-TIR-1")
    c_oil = Component(vehicle_id=v_oil.id, component_type="Engine Oil",
                      component_serial_number="PG-OIL-1")
    db.add_all([c_brake, c_tire, c_oil])
    db.commit()
    db.add(SensorReading(vehicle_id=v_brake.id, component_id=c_brake.id,
                         temperature=70.0, thickness=9.0,
                         braking_frequency=10, mileage=10.0))
    db.add(SensorReading(vehicle_id=v_tire.id, component_id=c_tire.id,
                         tread_depth_mm=6.5, tire_pressure_psi=32.0,
                         tire_temperature_c=40.0, alignment_status="OK",
                         temperature=None, thickness=None,
                         braking_frequency=None, mileage=101.0))
    db.commit()
    return v_brake, c_brake, v_tire, c_tire, v_oil, c_oil


def _cols(engine):
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT column_name FROM information_schema.columns "
            f"WHERE table_schema='{SCHEMA}' AND table_name='sensor_reading'"
        )).fetchall()
    return {r[0] for r in rows}


def test_migration_adds_columns_no_backfill(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _seed_vehicles(db)

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    cols = _cols(engine)
    for col in ("oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
                "oil_contamination_pct", "engine_hours"):
        assert col in cols  # (21) columns created

    # (22) existing values preserved; pre-existing non-oil rows untouched.
    brake_rows = db.query(SensorReading).all()
    assert len(brake_rows) == 2  # (19/25) no rows added or removed
    for row in brake_rows:
        assert row.oil_temperature_c is None
        assert row.oil_viscosity_cst is None
        assert row.oil_pressure_bar is None
        assert row.oil_contamination_pct is None
        assert row.engine_hours is None


def test_migration_idempotent_and_backup_gate(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _seed_vehicles(db)
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0  # (23) rerun succeeds
    rc = run_migration(["--dsn", DSN, "--schema", SCHEMA,
                        "--check-only"])
    assert rc == 0  # check-only needs no backup
    rc = run_migration(["--dsn", DSN, "--schema", SCHEMA])
    assert rc == 2  # (24) modification without backup proof refused


def test_manual_ingestion_ticks_restart_and_isolation(pg):
    from app.services import simulator_service as sim_svc

    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _, _, _, _, v_oil, c_oil = _seed_vehicles(db)
    v_multi = Vehicle(vehicle_id="PG-MULTI", vehicle_model="M",
                      manufacture_year=2023, mileage=0.0)
    db.add(v_multi)
    db.commit()
    c_multi_brake = Component(vehicle_id=v_multi.id, component_type="Brake Pad",
                              component_serial_number="PG-MBRK-1")
    c_multi_oil = Component(vehicle_id=v_multi.id, component_type="Engine Oil",
                            component_serial_number="PG-MOIL-1")
    db.add_all([c_multi_brake, c_multi_oil])
    db.commit()

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    sim_svc._load_config = lambda: {
        "PG-OIL": {"vehicle_id": "PG-OIL", "profile": "moderate",
                   "start_viscosity_cst": 11.5, "start_engine_hours": 0.0,
                   "start_mileage_km": 0.0},
        "PG-MULTI": {"vehicle_id": "PG-MULTI", "profile": "moderate",
                     "start_thickness_mm": 10.0, "start_mileage_km": 0.0,
                     "start_viscosity_cst": 11.5, "start_engine_hours": 0.0},
    }

    # (13) manual oil ingestion -> dedicated cols, carriers NULL.
    from fastapi import HTTPException

    res = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v_oil.id, component_id=c_oil.id, oil_temperature_c=95.0,
        oil_viscosity_cst=11.5, oil_pressure_bar=4.0,
        oil_contamination_pct=5.0, engine_hours=100.0, mileage=5000.0), db=db)
    row = db.query(SensorReading).filter(
        SensorReading.id == res["reading_id"]).one()
    assert float(row.oil_temperature_c) == 95.0
    assert float(row.oil_viscosity_cst) == 11.5
    assert float(row.oil_pressure_bar) == 4.0
    assert float(row.oil_contamination_pct) == 5.0
    assert float(row.engine_hours) == 100.0
    assert row.temperature is None and row.thickness is None
    assert row.braking_frequency is None
    assert row.tread_depth_mm is None and row.alignment_status is None

    # zero / boundary values accepted.
    res0 = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v_oil.id, component_id=c_oil.id, oil_temperature_c=-30.0,
        oil_viscosity_cst=0.0, oil_pressure_bar=0.0,
        oil_contamination_pct=0.0, engine_hours=100.0, mileage=5000.0), db=db)
    assert "reading_id" in res0

    # (16) invalid input -> 422 (out of range + decreasing hours).
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(SensorReadingCreate(
            vehicle_id=v_oil.id, component_id=c_oil.id, oil_temperature_c=95.0,
            oil_viscosity_cst=11.5, oil_pressure_bar=99.0,
            oil_contamination_pct=5.0, engine_hours=50.0, mileage=5001.0), db=db)
    assert exc.value.status_code == 422
    # foreign brake field rejected.
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(SensorReadingCreate(
            vehicle_id=v_oil.id, component_id=c_oil.id, oil_temperature_c=95.0,
            oil_viscosity_cst=11.5, oil_pressure_bar=4.0,
            oil_contamination_pct=5.0, engine_hours=200.0, mileage=6000.0,
            temperature=70.0), db=db)
    assert exc.value.status_code == 422
    assert "unexpected_field_for_engine_oil:temperature" in str(exc.value.detail)

    # (14) simulator ticks persist exactly one dedicated reading.
    out = sim_svc.run_simulation_tick(db, v_oil.id, c_oil.id,
                                      profile="moderate", scenario="normal",
                                      seed=7)
    assert "oil_viscosity_cst" in out
    assert not any(k in out for k in ("temperature", "thickness",
                                      "tread_depth_mm", "alignment_status"))
    assert out["has_enough_for_lstm"] is False
    assert out["meets_minimum_readings"] is False
    assert out["min_readings_required"] == 10
    tick_row = db.query(SensorReading).filter(
        SensorReading.id == out["reading_id"]).one()
    assert tick_row.thickness is None and tick_row.temperature is None
    assert tick_row.tread_depth_mm is None

    # restart restores persisted state (fresh process state).
    before = (float(tick_row.oil_viscosity_cst),
              float(tick_row.oil_contamination_pct),
              float(tick_row.engine_hours), float(tick_row.mileage))
    out2 = sim_svc.run_simulation_tick(db, v_oil.id, c_oil.id,
                                       profile="moderate", scenario="normal",
                                       seed=7)
    assert float(out2["oil_viscosity_cst"]) <= before[0] + 1e-9
    assert float(out2["oil_contamination_pct"]) >= before[1] - 1e-9
    assert float(out2["engine_hours"]) >= before[2] - 1e-9
    assert float(out2["mileage"]) >= before[3] - 1e-9

    # (17) multi-component vehicle configuration resolves by component_id.
    cfg = sim_svc.get_simulator_config(db, component_id=c_multi_oil.id)
    entry = next(v for v in cfg["vehicles"] if v["vehicle_id"] == "PG-MULTI")
    assert entry["component_type"] == "Engine Oil"
    assert entry["component_id"] == c_multi_oil.id
    cfg2 = sim_svc.get_simulator_config(db, component_id=c_multi_brake.id)
    entry2 = next(v for v in cfg2["vehicles"] if v["vehicle_id"] == "PG-MULTI")
    assert entry2["component_type"] == "Brake Pad"
    # (18) missing selection on a multi-type vehicle is explicit, never silent.
    cfg3 = sim_svc.get_simulator_config(db)
    entry3 = next(v for v in cfg3["vehicles"] if v["vehicle_id"] == "PG-MULTI")
    assert entry3["component_type"] is None
    assert entry3["component_id"] is None
    assert {e["component_type"] for e in cfg3["components"]
            if e["vehicle_id"] == "PG-MULTI"} == {"Brake Pad", "Engine Oil"}
    # mismatched selection rejected, never silent default.
    with pytest.raises(ValueError):
        sim_svc.get_simulator_config(db, component_id=999999)

    # (20) Engine Oil is now supported by the generalized Digital Twin update.
    twin = api.update_digital_twin(
        vehicle_id=v_oil.id, component_id=c_oil.id, db=db)
    assert twin["digital_twin"]["component_type"] == "Engine Oil"
    assert twin["digital_twin"]["status"] in (
        "HEALTHY", "GOOD", "WARNING", "CRITICAL", "INSUFFICIENT_DATA")
    assert "degradation" in twin["digital_twin"]
