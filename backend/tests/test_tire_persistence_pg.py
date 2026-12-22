"""Phase 2 PostgreSQL integration tests: dedicated Tire telemetry columns.

Isolation: all work happens in an isolated PostgreSQL schema
(``tire_phase2_test``) inside the database named by ``TEST_PG_DSN``.
Both the migration (via ``--schema``) and the application connections
(via ``search_path``) target that schema. The development database is
never touched. Skipped entirely when ``TEST_PG_DSN`` is unavailable.

Run:
    TEST_PG_DSN="dbname=smartfleet_test user=..." \
        venv/bin/python -m pytest backend/tests/test_tire_persistence_pg.py -v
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
SCHEMA = "tire_phase2_test"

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
from backend.migrate_tire_columns import main as run_migration  # noqa: E402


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


def _seed_legacy_carrier_rows(db):
    """Legacy Stage-1 shape: tire values in brake carrier columns."""
    v_brake = Vehicle(vehicle_id="PG-BRAKE", vehicle_model="M",
                      manufacture_year=2020, mileage=100.0)
    v_tire = Vehicle(vehicle_id="PG-TIRE", vehicle_model="M",
                     manufacture_year=2021, mileage=200.0)
    db.add_all([v_brake, v_tire])
    db.commit()
    c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                        component_serial_number="PG-BRK-1")
    c_tire = Component(vehicle_id=v_tire.id, component_type="Tire",
                       component_serial_number="PG-TIR-1")
    db.add_all([c_brake, c_tire])
    db.commit()
    db.add_all([
        # Brake row (must remain untouched by migration).
        SensorReading(vehicle_id=v_brake.id, component_id=c_brake.id,
                      temperature=70.0, thickness=9.0,
                      braking_frequency=10, mileage=10.0),
        # Tire carrier rows.
        SensorReading(vehicle_id=v_tire.id, component_id=c_tire.id,
                      temperature=40.0, thickness=6.5,
                      braking_frequency=None, mileage=101.0),
        SensorReading(vehicle_id=v_tire.id, component_id=c_tire.id,
                      temperature=41.0, thickness=6.0,
                      braking_frequency=None, mileage=102.0),
        # Tire row with no carriers (unmigratable -> stays NULL + warning).
        SensorReading(vehicle_id=v_tire.id, component_id=c_tire.id,
                      temperature=None, thickness=None,
                      braking_frequency=None, mileage=103.0),
    ])
    db.commit()
    return v_brake, c_brake, v_tire, c_tire


def _cols(engine):
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT column_name FROM information_schema.columns "
            f"WHERE table_schema='{SCHEMA}' AND table_name='sensor_reading'"
        )).fetchall()
    return {r[0] for r in rows}


def test_migration_adds_columns_and_backfills(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    v_brake, c_brake, v_tire, c_tire = _seed_legacy_carrier_rows(db)

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    cols = _cols(engine)
    for col in ("tread_depth_mm", "tire_pressure_psi",
                "tire_temperature_c", "alignment_status"):
        assert col in cols  # (1) columns added

    tire_rows = db.query(SensorReading).filter(
        SensorReading.component_id == c_tire.id).order_by(SensorReading.id).all()
    # (2) carrier values backfilled; pressure/alignment stay NULL.
    assert float(tire_rows[0].tread_depth_mm) == 6.5
    assert float(tire_rows[0].tire_temperature_c) == 40.0
    assert tire_rows[0].tire_pressure_psi is None
    assert tire_rows[0].alignment_status is None
    assert float(tire_rows[1].tread_depth_mm) == 6.0
    # Carriers preserved.
    assert float(tire_rows[0].thickness) == 6.5
    assert float(tire_rows[0].temperature) == 40.0
    # Unmigratable row stays NULL (warning path, not failure).
    assert tire_rows[2].tread_depth_mm is None
    assert tire_rows[2].tire_temperature_c is None

    brake_row = db.query(SensorReading).filter(
        SensorReading.component_id == c_brake.id).one()
    # (4) brake rows unchanged, tire columns NULL.
    assert float(brake_row.thickness) == 9.0
    assert brake_row.tread_depth_mm is None
    assert brake_row.tire_pressure_psi is None
    assert brake_row.tire_temperature_c is None
    assert brake_row.alignment_status is None


def test_migration_idempotent_and_never_overwrites(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _, _, _, c_tire = _seed_legacy_carrier_rows(db)
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    row = db.query(SensorReading).filter(
        SensorReading.component_id == c_tire.id,
        SensorReading.mileage == 101.0).one()
    # Simulate a corrected dedicated value, then rerun: must be kept.
    row.tread_depth_mm = 6.55
    db.commit()
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0  # (5) rerun succeeds
    db.refresh(row)
    assert float(row.tread_depth_mm) == 6.55  # (3) not overwritten


def test_migration_requires_backup(pg):
    rc = run_migration(["--dsn", DSN, "--schema", SCHEMA,
                        "--check-only"])
    assert rc == 0  # check-only needs no backup
    rc = run_migration(["--dsn", DSN, "--schema", SCHEMA])
    assert rc == 2  # modification without backup proof refused


def test_manual_ingestion_and_ticks_and_restart(pg):
    from app.services import simulator_service as sim_svc

    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    v_brake = Vehicle(vehicle_id="PG-B2", vehicle_model="M",
                      manufacture_year=2020, mileage=0.0)
    v_tire = Vehicle(vehicle_id="PG-T2", vehicle_model="M",
                     manufacture_year=2021, mileage=0.0)
    db.add_all([v_brake, v_tire])
    db.commit()
    c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                        component_serial_number="PG-BRK-2")
    c_tire = Component(vehicle_id=v_tire.id, component_type="Tire",
                       component_serial_number="PG-TIR-2")
    db.add_all([c_brake, c_tire])
    db.commit()

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    sim_svc._load_config = lambda: {
        "PG-T2": {"vehicle_id": "PG-T2", "profile": "moderate",
                  "start_tread_mm": 8.0, "start_mileage_km": 0.0},
        "PG-B2": {"vehicle_id": "PG-B2", "profile": "moderate",
                  "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
    }

    # (6) manual tire ingestion -> dedicated cols, NULL carriers.
    from fastapi import HTTPException

    res = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v_tire.id, component_id=c_tire.id, tread_depth_mm=6.5,
        tire_pressure_psi=32.0, tire_temperature_c=40.0, mileage=50.0,
        alignment_status="suspect"), db=db)
    row = db.query(SensorReading).filter(
        SensorReading.id == res["reading_id"]).one()
    assert float(row.tread_depth_mm) == 6.5
    assert float(row.tire_pressure_psi) == 32.0
    assert float(row.tire_temperature_c) == 40.0
    assert row.alignment_status == "SUSPECT"
    assert row.thickness is None and row.temperature is None
    assert row.braking_frequency is None

    # (7) zero/boundary values accepted.
    res0 = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v_tire.id, component_id=c_tire.id, tread_depth_mm=0.0,
        tire_pressure_psi=20.0, tire_temperature_c=-20.0, mileage=50.0), db=db)
    assert "reading_id" in res0

    # (8) invalid input -> 422.
    with pytest.raises(HTTPException) as exc:
        api.create_sensor_reading(SensorReadingCreate(
            vehicle_id=v_tire.id, component_id=c_tire.id,
            tread_depth_mm=6.0, tire_pressure_psi=999.0,
            tire_temperature_c=40.0, mileage=51.0), db=db)
    assert exc.value.status_code == 422

    # (9) simulator ticks persist dedicated fields.
    out = sim_svc.run_simulation_tick(db, v_tire.id, c_tire.id,
                                      profile="moderate", scenario="normal",
                                      seed=7)
    assert "tread_depth_mm" in out and "thickness" not in out
    tick_row = db.query(SensorReading).filter(
        SensorReading.id == out["reading_id"]).one()
    assert tick_row.thickness is None and tick_row.temperature is None
    assert tick_row.tread_depth_mm is not None
    assert tick_row.alignment_status in ("OK", "SUSPECT", "MISALIGNED")

    # (10) restart restores persisted state (fresh process state).
    before = (float(tick_row.tread_depth_mm), float(tick_row.mileage))
    out2 = sim_svc.run_simulation_tick(db, v_tire.id, c_tire.id,
                                       profile="moderate", scenario="normal",
                                       seed=7)
    assert float(out2["tread_depth_mm"]) <= before[0] + 1e-9
    assert float(out2["mileage"]) >= before[1] - 1e-9

    # (11) legacy carrier row falls back correctly.
    db.add(SensorReading(
        vehicle_id=v_tire.id, component_id=c_tire.id,
        temperature=42.0, thickness=5.5, braking_frequency=None,
        mileage=9999.0, tread_depth_mm=None, tire_temperature_c=None,
        tire_pressure_psi=None, alignment_status=None))
    db.commit()
    out3 = sim_svc.run_simulation_tick(db, v_tire.id, c_tire.id,
                                       profile="moderate", scenario="normal",
                                       seed=7)
    assert float(out3["mileage"]) >= 9999.0 - 1e-9

    # (12) brake regression: brake ingestion + tick unchanged.
    res_b = api.create_sensor_reading(SensorReadingCreate(
        vehicle_id=v_brake.id, component_id=c_brake.id, temperature=70.0,
        thickness=9.0, braking_frequency=10, mileage=5.0), db=db)
    brow = db.query(SensorReading).filter(
        SensorReading.id == res_b["reading_id"]).one()
    assert brow.tread_depth_mm is None and brow.alignment_status is None
    out_b = sim_svc.run_simulation_tick(db, v_brake.id, c_brake.id,
                                        profile="moderate", scenario="normal",
                                        seed=7)
    assert "thickness" in out_b and "tread_depth_mm" not in out_b
