"""Stage 1 tests: prototype fleet init planning, safety gates, and apply.

Unit tests for ``build_plan`` need no database. PostgreSQL tests use an
isolated schema (``fleet_init_stage1``) inside the database named by
``TEST_PG_DSN`` and never touch the development database. PG tests are
skipped when ``TEST_PG_DSN`` is unavailable.

Run:
    TEST_PG_DSN="host=/tmp/pg_test port=54398 dbname=x user=y" \\
        venv/bin/python -m pytest backend/tests/test_init_prototype_fleet.py -v
"""

import json
import os
import sys

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

DSN = os.getenv("TEST_PG_DSN", "")
SCHEMA = "fleet_init_stage1"

needs_pg = pytest.mark.skipif(
    not DSN, reason="TEST_PG_DSN not configured; skipping PG integration tests."
)

import psycopg2  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.database.database import Base  # noqa: E402
from app.models.component import Component  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402

from backend.init_prototype_fleet import (  # noqa: E402
    COMPONENT_TYPES,
    build_plan,
    load_fleet_config,
    main as run_init,
)


def _dsn_with_schema(dsn, schema):
    if "://" in dsn:
        sep = "&" if "?" in dsn else "?"
        return f"{dsn}{sep}options=-csearch_path={schema}"
    return f"{dsn} options='-csearch_path={schema}'"


def _tmp_config(tmp_path):
    cfg = {"vehicles": [
        {"vehicle_id": "T-FLEET-01", "vehicle_model": "CityHatch",
         "manufacture_year": 2023, "profile": "light",
         "start_thickness_mm": 9.5, "start_mileage_km": 15000.0},
        {"vehicle_id": "T-FLEET-02", "vehicle_model": "Sedan",
         "manufacture_year": 2022, "profile": "moderate",
         "start_thickness_mm": 8.0, "start_mileage_km": 30000.0},
    ]}
    path = tmp_path / "fleet_config.json"
    path.write_text(json.dumps(cfg))
    return str(path), cfg["vehicles"]


def _counts(db):
    return (db.query(Vehicle).count(), db.query(Component).count())


# ---------------------------------------------------------------------------
# Pure unit tests (no database).
# ---------------------------------------------------------------------------

def test_real_config_has_four_vehicles_and_types():
    specs = load_fleet_config(os.path.join(
        PROJECT_ROOT, "simulator", "live_fleet_config.json"))
    assert [s["vehicle_id"] for s in specs] == [
        "LIVE-FLEET-01", "LIVE-FLEET-02", "LIVE-FLEET-03", "LIVE-FLEET-04"]
    assert [s["profile"] for s in specs] == [
        "light", "moderate", "heavy", "aggressive"]
    assert COMPONENT_TYPES == ("Brake Pad", "Tire", "Engine Oil", "Battery")


def test_build_plan_empty_db(tmp_path):
    _, specs = _tmp_config(tmp_path)
    plan = build_plan(specs, [], [])
    assert len(plan["vehicles_to_create"]) == 2
    assert len(plan["components_to_create"]) == 8
    assert plan["reused_vehicles"] == [] and plan["reused_components"] == []
    assert plan["conflicts"] == []
    serials = sorted(c["component_serial_number"]
                     for c in plan["components_to_create"])
    assert serials == sorted([
        "T-FLEET-01-BRK-01", "T-FLEET-01-TIR-01", "T-FLEET-01-OIL-01",
        "T-FLEET-01-BAT-01", "T-FLEET-02-BRK-01", "T-FLEET-02-TIR-01",
        "T-FLEET-02-OIL-01", "T-FLEET-02-BAT-01"])
    # Deterministic: repeated planning is identical.
    assert build_plan(specs, [], []) == plan


def test_build_plan_reuses_existing(tmp_path):
    _, specs = _tmp_config(tmp_path)
    db_vs = [{"id": 10, "vehicle_id": "T-FLEET-01"}]
    db_cs = [{"id": 20, "vehicle_id": 10, "component_type": "Brake Pad",
              "component_serial_number": "T-FLEET-01-BRK-01"}]
    plan = build_plan(specs, db_vs, db_cs)
    assert len(plan["vehicles_to_create"]) == 1  # only T-FLEET-02
    reused = {(c["vehicle_id"], c["component_type"]): c["id"]
              for c in plan["reused_components"]}
    assert reused[("T-FLEET-01", "Brake Pad")] == 20  # PK preserved
    assert len(plan["components_to_create"]) == 7
    assert plan["conflicts"] == []


def test_build_plan_serial_conflict_and_duplicates(tmp_path):
    _, specs = _tmp_config(tmp_path)
    db_vs = [{"id": 10, "vehicle_id": "T-FLEET-01"}]
    db_cs = [
        {"id": 20, "vehicle_id": 99, "component_type": "Battery",  # other vehicle
         "component_serial_number": "T-FLEET-01-BAT-01"},  # clashes
        {"id": 21, "vehicle_id": 10, "component_type": "Tire",
         "component_serial_number": "OTHER-1"},  # legit existing tire
        {"id": 22, "vehicle_id": 10, "component_type": "Tire",
         "component_serial_number": "OTHER-2"},  # duplicate type
    ]
    plan = build_plan(specs, db_vs, db_cs)
    kinds = {c["kind"] for c in plan["conflicts"]}
    assert kinds == {"serial_conflict", "duplicate_component_type"}
    serial = next(c for c in plan["conflicts"]
                  if c["kind"] == "serial_conflict")
    assert serial["serial"] == "T-FLEET-01-BAT-01"
    assert serial["component_type"] == "Battery"
    dup = next(c for c in plan["conflicts"]
               if c["kind"] == "duplicate_component_type")
    assert sorted(dup["component_ids"]) == [21, 22]
    # No insert proposed for the conflicted (vehicle, type).
    assert not [c for c in plan["components_to_create"]
                if (c["vehicle_id"], c["component_type"])
                == ("T-FLEET-01", "Battery")]


def test_registry_types_operational():
    from app.components.registry import get_spec, is_operational
    for ctype in COMPONENT_TYPES:
        assert is_operational(ctype), ctype
        assert get_spec(ctype).profiles == (
            "light", "moderate", "heavy", "aggressive")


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

    dsn_schema = _dsn_with_schema(DSN, SCHEMA)
    engine = create_engine("postgresql+psycopg2://",
                           creator=lambda: psycopg2.connect(dsn_schema))
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    db = session_factory()

    dump = tmp_path / "pre_init.dump"
    dump.write_text("fake-but-nonempty-backup")
    yield {"db": db, "engine": engine, "dump": str(dump),
           "dsn": dsn_schema}

    db.close()
    admin = psycopg2.connect(DSN)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;')
    admin.close()


def _seed_partial(db):
    v = Vehicle(vehicle_id="T-FLEET-01", vehicle_model="CityHatch",
                manufacture_year=2023, mileage=15000.0)
    db.add(v)
    db.commit()
    db.add(Component(vehicle_id=v.id, component_type="Brake Pad",
                     component_serial_number="T-FLEET-01-BRK-01"))
    db.commit()


@needs_pg
def test_dry_run_performs_zero_writes(pg, tmp_path):
    cfg_path, _ = _tmp_config(tmp_path)
    _seed_partial(pg["db"])
    before = _counts(pg["db"])
    rc = run_init(["--dry-run", "--dsn", pg["dsn"], "--config", cfg_path])
    assert rc == 0
    pg["db"].expire_all()
    assert _counts(pg["db"]) == before  # nothing inserted or modified


@needs_pg
def test_apply_is_idempotent(pg, tmp_path, capsys):
    cfg_path, _ = _tmp_config(tmp_path)
    _seed_partial(pg["db"])
    rc = run_init(["--apply", "--dsn", pg["dsn"], "--config", cfg_path,
                   "--backup-dump", pg["dump"]])
    assert rc == 0
    pg["db"].expire_all()
    assert _counts(pg["db"]) == (2, 8)  # 2 vehicles, 4+4 components
    serials = sorted(
        r[0] for r in pg["db"].query(Component.component_serial_number).all())
    assert serials == sorted([
        "T-FLEET-01-BRK-01", "T-FLEET-01-TIR-01", "T-FLEET-01-OIL-01",
        "T-FLEET-01-BAT-01", "T-FLEET-02-BRK-01", "T-FLEET-02-TIR-01",
        "T-FLEET-02-OIL-01", "T-FLEET-02-BAT-01"])
    # Re-apply inserts nothing and still succeeds.
    rc = run_init(["--apply", "--dsn", pg["dsn"], "--config", cfg_path,
                   "--backup-dump", pg["dump"]])
    assert rc == 0
    pg["db"].expire_all()
    assert _counts(pg["db"]) == (2, 8)
    out = capsys.readouterr().out
    assert "Components to create: 0" in out


@needs_pg
def test_apply_requires_backup(pg, tmp_path):
    cfg_path, _ = _tmp_config(tmp_path)
    before = _counts(pg["db"])
    rc = run_init(["--apply", "--dsn", pg["dsn"], "--config", cfg_path])
    assert rc == 2
    pg["db"].expire_all()
    assert _counts(pg["db"]) == before  # nothing written
