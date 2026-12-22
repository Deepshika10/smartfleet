"""Phase 4 Stage 2 tests: dedicated Battery columns and migration safety.

Isolation: all PostgreSQL work happens in an isolated schema
(``battery_phase4_test``) inside the database named by ``TEST_PG_DSN``.
Both the migration (via ``--schema``) and the application connections
(via ``search_path``) target that schema. The development database is
never touched. PG-dependent tests skip entirely when ``TEST_PG_DSN``
is unavailable; model/SQL/unit checks always run.

Run:
    TEST_PG_DSN="dbname=smartfleet_test user=..." \
        venv/bin/python -m pytest backend/tests/test_battery_persistence_pg.py -v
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
SCHEMA = "battery_phase4_test"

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

from app.schemas.sensor_reading import SensorReadingCreate  # noqa: E402
from backend import migrate_battery_columns as mig  # noqa: E402
from backend.migrate_battery_columns import main as run_migration  # noqa: E402


EXPECTED_COLUMNS = (
    "state_of_charge_pct",
    "battery_temperature_c",
    "charge_cycles",
    "internal_resistance_mohm",
    "voltage_v",
)


# ---------------------------------------------------------------------------
# Non-PG checks: model, SQL content, backup gate (no database required).
# ---------------------------------------------------------------------------

def test_model_columns_present_and_nullable():
    table = SensorReading.__table__
    for col in EXPECTED_COLUMNS:
        assert col in table.c, f"missing model column: {col}"
        assert table.c[col].nullable, f"column not nullable: {col}"
        assert isinstance(table.c[col].type, type(table.c["mileage"].type))
    # Existing columns untouched.
    for col in ("temperature", "thickness", "braking_frequency", "mileage",
                "tread_depth_mm", "oil_temperature_c", "engine_hours"):
        assert col in table.c


def test_shared_schema_declares_battery_fields_optional():
    fields = SensorReadingCreate.model_fields
    for col in EXPECTED_COLUMNS:
        assert col in fields, f"missing schema field: {col}"
        assert fields[col].is_required() is False
    # Pydantic default behavior retained: unknown fields ignored, not errors.
    r = SensorReadingCreate(vehicle_id=1, component_id=2,
                            state_of_charge_pct=80.0,
                            battery_temperature_c=25.0, charge_cycles=1.0,
                            internal_resistance_mohm=45.0, voltage_v=380.0,
                            mileage=10.0, temperature=70.0)
    assert r.state_of_charge_pct == 80.0
    assert r.temperature == 70.0  # cross-component field visible for rejection


def test_migration_sql_contains_all_columns():
    assert set(mig.NEW_COLUMNS) == set(
        (c, "DOUBLE PRECISION") for c in EXPECTED_COLUMNS
    )
    assert mig.TABLE == "sensor_reading"
    # No destructive or fabricating statements are executed: inspect only
    # the cur.execute() call sites in main() (docstring prose excluded).
    import inspect as py_inspect
    import re as py_re
    src = py_inspect.getsource(mig.main)
    executed = " ".join(py_re.findall(r"cur\.execute\(\s*f?\"\"\"(.*?)\"\"\"",
                                       src, py_re.DOTALL))
    executed += " ".join(py_re.findall(r"cur\.execute\(\s*f?'(.*?)'",
                                       src, py_re.DOTALL))
    for stmt in ("DROP", "DELETE FROM", "UPDATE ", "INSERT INTO",
                 "SET state_of_charge_pct", "SET battery_temperature_c"):
        assert stmt not in executed, f"unexpected statement: {stmt}"


def test_backup_gate_without_database(tmp_path):
    # No --backup-dump and no attestation -> refusal (no DB touched: the
    # backup check runs before any connection is opened).
    rc = run_migration(["--dsn", "dbname=nonexistent", "--schema", "public"])
    assert rc == 2
    missing = tmp_path / "missing.dump"
    rc = run_migration(["--dsn", "dbname=nonexistent", "--schema", "public",
                        "--backup-dump", str(missing)])
    assert rc == 2
    empty = tmp_path / "empty.dump"
    empty.write_text("")
    rc = run_migration(["--dsn", "dbname=nonexistent", "--schema", "public",
                        "--backup-dump", str(empty)])
    assert rc == 2


# ---------------------------------------------------------------------------
# PostgreSQL integration tests (isolated schema).
# ---------------------------------------------------------------------------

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
    v_oil = Vehicle(vehicle_id="PG-OIL", vehicle_model="M",
                    manufacture_year=2021, mileage=200.0)
    db.add_all([v_brake, v_oil])
    db.commit()
    c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                        component_serial_number="PG-BRK-1")
    c_oil = Component(vehicle_id=v_oil.id, component_type="Engine Oil",
                      component_serial_number="PG-OIL-1")
    db.add_all([c_brake, c_oil])
    db.commit()
    db.add(SensorReading(vehicle_id=v_brake.id, component_id=c_brake.id,
                         temperature=70.0, thickness=9.0,
                         braking_frequency=10, mileage=10.0))
    db.add(SensorReading(vehicle_id=v_oil.id, component_id=c_oil.id,
                         oil_temperature_c=95.0, oil_viscosity_cst=11.5,
                         oil_pressure_bar=4.0, oil_contamination_pct=5.0,
                         engine_hours=100.0, temperature=None, thickness=None,
                         braking_frequency=None, tread_depth_mm=None,
                         tire_pressure_psi=None, tire_temperature_c=None,
                         alignment_status=None, mileage=5000.0))
    db.commit()
    return v_brake, c_brake, v_oil, c_oil


def _cols(engine):
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            f"WHERE table_schema='{SCHEMA}' AND table_name='sensor_reading'"
        )).fetchall()
    return {r[0]: r[1] for r in rows}


@needs_pg
def test_migration_adds_columns_no_backfill(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _seed_vehicles(db)

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    cols = _cols(engine)
    for col in EXPECTED_COLUMNS:
        assert col in cols
        assert cols[col] == "double precision"

    # No backfill: new columns NULL on all pre-existing rows.
    assert db.query(SensorReading).count() == 2
    for row in db.query(SensorReading).all():
        for col in EXPECTED_COLUMNS:
            assert getattr(row, col) is None
    # Existing values preserved.
    brake = db.query(SensorReading).filter(
        SensorReading.temperature == 70.0).one()
    assert float(brake.thickness) == 9.0
    oil = db.query(SensorReading).filter(
        SensorReading.oil_temperature_c == 95.0).one()
    assert float(oil.engine_hours) == 100.0


@needs_pg
def test_migration_idempotent_and_check_only(pg):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _seed_vehicles(db)

    # check-only performs no DDL: drop the new columns first, run
    # check-only, and confirm they are still absent.
    with engine.begin() as conn:
        for col in EXPECTED_COLUMNS:
            conn.execute(text(
                f'ALTER TABLE "{SCHEMA}"."sensor_reading" DROP COLUMN IF EXISTS {col};'
            ))
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA, "--check-only"]) == 0
    assert all(c not in _cols(engine) for c in EXPECTED_COLUMNS)

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    before = _cols(engine)
    # Rerun succeeds (idempotent).
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    assert _cols(engine) == before


@needs_pg
def test_preexisting_battery_rows_reported(pg, capsys):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    v = Vehicle(vehicle_id="PG-BAT", vehicle_model="M",
                manufacture_year=2022, mileage=0.0)
    db.add(v)
    db.commit()
    c = Component(vehicle_id=v.id, component_type="Battery",
                  component_serial_number="PG-BAT-1")
    db.add(c)
    db.commit()
    db.add(SensorReading(vehicle_id=v.id, component_id=c.id, mileage=5.0))
    db.commit()

    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
    out = capsys.readouterr().out
    assert "pre-existing Battery rows" in out
    row = db.query(SensorReading).filter(
        SensorReading.component_id == c.id).one()
    for col in EXPECTED_COLUMNS:
        assert getattr(row, col) is None


@needs_pg
def test_contamination_check_fails_safe(pg, capsys):
    db, engine, dump = pg["db"], pg["engine"], pg["dump"]
    _, c_brake, _, _ = _seed_vehicles(db)
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0

    # Simulate contamination: a non-Battery row carrying Battery values.
    bad = db.query(SensorReading).filter(
        SensorReading.component_id == c_brake.id).one()
    bad.state_of_charge_pct = 80.0
    bad.voltage_v = 380.0
    db.commit()

    rc = run_migration(["--dsn", DSN, "--backup-dump", dump,
                        "--schema", SCHEMA])
    assert rc != 0
    err = capsys.readouterr().err + capsys.readouterr().out
    assert str(bad.id) in err
    # Data intact: nothing deleted, overwritten, or repaired.
    db.refresh(bad)
    assert float(bad.state_of_charge_pct) == 80.0
    assert float(bad.temperature) == 70.0

    # Safe retry after cleanup succeeds.
    bad.state_of_charge_pct = None
    bad.voltage_v = None
    db.commit()
    assert run_migration(["--dsn", DSN, "--backup-dump", dump,
                          "--schema", SCHEMA]) == 0
