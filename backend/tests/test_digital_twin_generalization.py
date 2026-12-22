"""Tests for generalized Digital Twin backend (Stage 3A/3B/3C).

Isolation: every test uses an in-memory SQLite database and never touches the
development database. PostgreSQL migration execution is intentionally not
exercised here (see ``backend/tests/test_battery_persistence_pg.py`` patterns
for isolated-schema PG tests). The migration's backup gate and idempotent
column definitions are tested without a live connection.
"""

import json
import os
import sys
import types
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.database.database import Base  # noqa: E402
from app.models.component import Component  # noqa: E402
from app.models.digital_twin import DigitalTwinState  # noqa: E402
from app.models.prediction import RULPrediction  # noqa: E402
from app.models.sensor_reading import SensorReading  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402

import app.main as api  # noqa: E402
from app.services import digital_twin_service as svc  # noqa: E402


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def _pair(db, name, component_type, serial):
    vehicle = Vehicle(
        vehicle_id=name,
        vehicle_model="M",
        manufacture_year=2020,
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


def _add_tire_readings(db, vehicle, component, count=12, pressure=32.0,
                       temperature=25.0, alignment="OK", step=0.1):
    base = datetime(2026, 1, 1)
    for i in range(count):
        db.add(SensorReading(
            vehicle_id=vehicle.id,
            component_id=component.id,
            timestamp=base + timedelta(hours=i),
            tread_depth_mm=round(8.0 - step * i, 6),
            tire_pressure_psi=pressure,
            tire_temperature_c=temperature,
            alignment_status=alignment,
            mileage=10.0 * i,
        ))
    db.commit()


def _add_oil_readings(db, vehicle, component, count=12):
    base = datetime(2026, 1, 1)
    for i in range(count):
        db.add(SensorReading(
            vehicle_id=vehicle.id,
            component_id=component.id,
            timestamp=base + timedelta(hours=i),
            oil_temperature_c=(130.0 if i == count - 1 else 95.0),
            oil_viscosity_cst=11.5,
            oil_pressure_bar=(1.0 if i == count - 1 else 4.0),
            oil_contamination_pct=round(1.0 + 0.03 * i, 6),
            engine_hours=10.0 * i,
            mileage=100.0 * i,
        ))
    db.commit()


def _add_battery_readings(db, vehicle, component, count=12, growth=0.5):
    base = datetime(2026, 1, 1)
    for i in range(count):
        db.add(SensorReading(
            vehicle_id=vehicle.id,
            component_id=component.id,
            timestamp=base + timedelta(hours=i),
            state_of_charge_pct=80.0,
            battery_temperature_c=25.0,
            charge_cycles=float(i),
            internal_resistance_mohm=round(45.0 + growth * i, 6),
            voltage_v=380.0,
            mileage=100.0 * i,
        ))
    db.commit()


# ---------------------------------------------------------------------------
# Brake Pad regression
# ---------------------------------------------------------------------------

def test_brake_formula_and_response_unchanged(db):
    assert svc.calculate_health_score(8.0, 65.0, 12.0) == 82.06
    assert svc.determine_status(82.06) == "HEALTHY"
    assert svc.determine_status(50.0) == "WARNING"
    assert svc.determine_status(10.0) == "CRITICAL"
    assert svc.calculate_degradation_rate(9.0, 8.0, 1000.0) == 0.001
    # Legacy compatibility exception: no usable trend returns 0.0.
    assert svc.calculate_degradation_rate(9.0, 9.0, 0.0) == 0.0

    vehicle, component = _pair(db, "BRK-1", "Brake Pad", "BRK-S1")
    base = datetime(2026, 1, 1)
    db.add_all([
        SensorReading(vehicle_id=vehicle.id, component_id=component.id,
                      timestamp=base, temperature=60.0, thickness=9.0,
                      braking_frequency=10.0, mileage=0.0),
        SensorReading(vehicle_id=vehicle.id, component_id=component.id,
                      timestamp=base + timedelta(hours=1), temperature=65.0,
                      thickness=8.0, braking_frequency=12.0, mileage=1000.0),
    ])
    db.commit()

    result = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    twin = result["digital_twin"]
    assert result["message"] == "Digital Twin updated successfully"
    # Existing Brake Pad response keys and values are preserved exactly.
    assert set(twin) == {
        "vehicle_id", "component_id", "health_score", "degradation_rate",
        "temperature", "thickness", "braking_frequency", "mileage", "status",
    }
    assert twin["health_score"] == 82.06
    assert twin["status"] == "HEALTHY"
    assert twin["degradation_rate"] == 0.001
    assert twin["temperature"] == 65.0

    latest = api.get_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert latest["health_score"] == 82.06
    assert latest["component_type"] == "Brake Pad"
    assert latest["degradation"]["unit"] == "mm/km"
    assert latest["degradation"]["basis"] == "legacy_brake_formula"


def test_brake_no_data_legacy_error(db):
    vehicle, component = _pair(db, "BRK-2", "Brake Pad", "BRK-S2")
    result = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert result == {"error": "No sensor data found"}
    # No state appended for legacy Brake no-data behavior.
    assert db.query(DigitalTwinState).count() == 0


# ---------------------------------------------------------------------------
# Tire
# ---------------------------------------------------------------------------

def test_tire_health_and_degradation(db):
    vehicle, component = _pair(db, "TIR-1", "Tire", "TIR-S1")
    _add_tire_readings(db, vehicle, component)

    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["component_type"] == "Tire"
    assert twin["health_score"] == 82.81
    assert twin["status"] == "HEALTHY"
    assert twin["degradation"]["available"] is True
    assert twin["degradation"]["metric"] == "tread_depth_mm"
    assert twin["degradation"]["unit"] == "mm/1000km"
    assert twin["degradation"]["value"] == pytest.approx(10.0)
    assert twin["degradation_rate"] == pytest.approx(10.0)
    assert twin["data_provenance"] == "persisted_vehicle_telemetry"
    assert twin["telemetry"]["tread_depth_mm"] == 6.9

    latest = api.get_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert latest["health_score"] == 82.81
    assert latest["degradation"]["unit"] == "mm/1000km"

    stored = db.query(DigitalTwinState).one()
    assert json.loads(stored.health_context)["health_status"] == "HEALTHY"
    assert json.loads(stored.telemetry_snapshot)["tread_depth_mm"] == 6.9


def test_tire_insufficient_data_persists_nulls(db):
    vehicle, component = _pair(db, "TIR-2", "Tire", "TIR-S2")
    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]

    assert twin["component_type"] == "Tire"
    assert twin["health_score"] is None
    assert twin["degradation_rate"] is None
    assert twin["status"] == "INSUFFICIENT_DATA"
    assert twin["degradation"]["available"] is False
    assert twin["degradation"]["value"] is None
    assert twin["telemetry"] == {}
    assert twin["data_provenance"] == "persisted_vehicle_telemetry"

    stored = db.query(DigitalTwinState).one()
    assert stored.health_score is None
    assert stored.degradation_rate is None  # never fabricated zero
    assert stored.status == "INSUFFICIENT_DATA"


def test_tire_flat_wear_is_unavailable_not_zero(db):
    vehicle, component = _pair(db, "TIR-3", "Tire", "TIR-S3")
    _add_tire_readings(db, vehicle, component, step=0.0)
    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]

    # Health is still available from current tread, but a flat trend is not a
    # valid degradation signal: unavailable (NULL), not a fabricated 0.0.
    assert twin["health_score"] is not None
    assert twin["degradation"]["available"] is False
    assert twin["degradation_rate"] is None


# ---------------------------------------------------------------------------
# Engine Oil
# ---------------------------------------------------------------------------

def test_oil_binding_driver_and_separate_flags(db):
    vehicle, component = _pair(db, "OIL-1", "Engine Oil", "OIL-S1")
    _add_oil_readings(db, vehicle, component)

    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["component_type"] == "Engine Oil"
    assert twin["health_score"] == 83.38
    assert twin["status"] == "HEALTHY"
    assert twin["degradation"]["available"] is True
    assert twin["degradation"]["metric"] == "oil_contamination_pct"
    assert twin["degradation"]["unit"] == "%/engine_hour"
    assert twin["degradation"]["basis"] == "theil_sen_binding_service_limit_driver"
    assert twin["degradation"]["details"]["binding_driver"] == "contamination"

    codes = {flag["code"] for flag in twin["abnormal_flags"]}
    assert "temperature_high" in codes
    assert "pressure_low" in codes
    # Condition flags never replace the degradation driver/unit.
    assert twin["degradation"]["unit"] == "%/engine_hour"


def test_oil_insufficient_data_persists_nulls(db):
    vehicle, component = _pair(db, "OIL-2", "Engine Oil", "OIL-S2")
    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["health_score"] is None
    assert twin["degradation_rate"] is None
    assert twin["status"] == "INSUFFICIENT_DATA"


# ---------------------------------------------------------------------------
# Battery
# ---------------------------------------------------------------------------

def test_battery_resistance_health_and_soh_caveat(db):
    vehicle, component = _pair(db, "BAT-1", "Battery", "BAT-S1")
    _add_battery_readings(db, vehicle, component)

    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["component_type"] == "Battery"
    assert twin["health_score"] == 84.29
    assert twin["status"] == "HEALTHY"
    assert twin["degradation"]["available"] is True
    assert twin["degradation"]["metric"] == "internal_resistance_mohm"
    assert twin["degradation"]["unit"] == "mΩ/EFC"
    assert twin["degradation"]["value"] == pytest.approx(0.5)
    assert twin["explanation"]["capacity_soh_available"] is False
    assert "not capacity-based" in twin["explanation"]["capacity_soh_note"].lower()
    indicator = twin["health_indicators"][0]
    assert indicator["capacity_soh_available"] is False


def test_battery_flat_resistance_unavailable_not_zero(db):
    vehicle, component = _pair(db, "BAT-2", "Battery", "BAT-S2")
    _add_battery_readings(db, vehicle, component, growth=0.0)
    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["health_score"] is not None
    assert twin["degradation"]["available"] is False
    assert twin["degradation_rate"] is None


# ---------------------------------------------------------------------------
# Validation, history, provenance
# ---------------------------------------------------------------------------

def test_association_validation(db):
    vehicle, component = _pair(db, "VAL-1", "Tire", "VAL-S1")
    other, _ = _pair(db, "VAL-2", "Tire", "VAL-S2")

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        api.update_digital_twin(
            vehicle_id=other.id, component_id=component.id, db=db)
    assert exc.value.status_code == 422

    with pytest.raises(HTTPException) as exc:
        api.update_digital_twin(
            vehicle_id=999999, component_id=component.id, db=db)
    assert exc.value.status_code == 404

    with pytest.raises(HTTPException) as exc:
        api.get_digital_twin_history(
            vehicle_id=other.id, component_id=component.id, limit=10, db=db)
    assert exc.value.status_code == 422

    # No state written by any rejected call.
    assert db.query(DigitalTwinState).count() == 0


def test_append_only_history_and_latest(db):
    vehicle, component = _pair(db, "HIS-1", "Tire", "HIS-S1")
    _add_tire_readings(db, vehicle, component)

    first = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    second = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]

    assert db.query(DigitalTwinState).count() == 2  # never overwritten
    history = api.get_digital_twin_history(
        vehicle_id=vehicle.id, component_id=component.id, limit=50, db=db)
    assert history["component_type"] == "Tire"
    assert len(history["states"]) == 2
    ids = [state["id"] for state in history["states"]]
    assert ids == sorted(ids, reverse=True)
    assert history["states"][0]["id"] == second["id"]

    latest = api.get_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert latest["id"] == second["id"]
    assert latest["health_score"] == first["health_score"]


def test_no_implicit_prediction_and_persisted_provenance(db, monkeypatch):
    vehicle, component = _pair(db, "PROV-1", "Tire", "PROV-S1")
    _add_tire_readings(db, vehicle, component)

    def _boom(*args, **kwargs):
        raise AssertionError("prediction inference must not run during twin update")

    monkeypatch.setattr(api, "predict_component_analytics", _boom)

    twin = api.update_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)["digital_twin"]
    assert twin["data_provenance"] == "persisted_vehicle_telemetry"
    assert db.query(RULPrediction).count() == 0
    assert db.query(DigitalTwinState).count() == 1


# ---------------------------------------------------------------------------
# Migration (static / backup gate only; no live DDL)
# ---------------------------------------------------------------------------

def test_migration_backup_gate_and_column_definitions(tmp_path):
    import argparse

    import migrate_digital_twin_columns as migration

    names = {name for name, _ in migration.NEW_COLUMNS}
    assert {
        "component_type", "health_confidence", "degradation_available",
        "degradation_metric", "degradation_unit", "degradation_basis",
        "health_context", "telemetry_snapshot", "data_provenance",
    } <= names
    assert set(migration.NULLABLE_COLUMNS) == {"health_score", "degradation_rate"}

    dump = tmp_path / "pre_migration.sql"
    dump.write_text("-- backup\n")
    ok_args = argparse.Namespace(backup_dump=str(dump), i_confirm_backup_exists=False)
    may_modify, mode = migration._check_backup(ok_args)
    assert may_modify is True and mode.startswith("dump-file:")

    empty = tmp_path / "empty.sql"
    empty.write_text("")
    may_modify, _ = migration._check_backup(
        argparse.Namespace(backup_dump=str(empty), i_confirm_backup_exists=False))
    assert may_modify is False

    # No backup proof => refuse before connecting to PostgreSQL.
    assert migration.main(["--dsn", "dbname=does_not_matter"]) == 2


# ---------------------------------------------------------------------------
# Migration simulation (fake psycopg2; no real database, no DDL executed)
# ---------------------------------------------------------------------------

# The original pre-migration schema (from the latest backup dump).
_ORIGINAL_COLUMNS = {
    "id": ("integer", "NO"),
    "vehicle_id": ("integer", "NO"),
    "component_id": ("integer", "NO"),
    "health_score": ("double precision", "NO"),
    "degradation_rate": ("double precision", "NO"),
    "current_temperature": ("double precision", "YES"),
    "current_thickness": ("double precision", "YES"),
    "current_braking_frequency": ("double precision", "YES"),
    "current_mileage": ("double precision", "YES"),
    "status": ("character varying", "NO"),
    "last_updated": ("timestamp without time zone", "YES"),
}

_PARTIAL_COLUMNS = {
    **_ORIGINAL_COLUMNS,
    "health_score": ("double precision", "YES"),
    "degradation_rate": ("double precision", "YES"),
    "component_type": ("character varying", "YES"),
    "health_confidence": ("character varying", "YES"),
    "degradation_available": ("boolean", "YES"),
    "degradation_metric": ("character varying", "YES"),
    "degradation_unit": ("character varying", "YES"),
    "degradation_basis": ("character varying", "YES"),
    "health_context": ("text", "YES"),
    "telemetry_snapshot": ("text", "YES"),
    "data_provenance": ("character varying", "YES"),
}


class _FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.conn.executed.append(sql)
        low = " ".join(sql.lower().split())
        if low.startswith("select version"):
            self._rows = [("PostgreSQL 14.0",)]
        elif "to_regclass" in low:
            self._rows = [("present",)]
        elif "information_schema.columns" in low:
            self._rows = [
                (name, dtype, nullable)
                for name, (dtype, nullable) in self.conn.columns.items()
            ]
        elif "left join" in low and "c.id is null" in low and "count(*)" in low:
            self._rows = [(len(self.conn.orphan_ids),)]
        elif "select distinct dt.component_id" in low:
            self._rows = [(value,) for value in self.conn.orphan_ids]
        elif low.startswith("select c.component_type"):
            self._rows = []
        elif low.startswith("select count(*)"):
            self._rows = [(0,)]
        else:
            self._rows = []

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    @property
    def rowcount(self):
        return 0


class _FakeConnection:
    def __init__(self, columns, orphan_ids):
        self.columns = columns
        self.orphan_ids = list(orphan_ids)
        self.executed = []
        self.autocommit = False

    def cursor(self):
        return _FakeCursor(self)

    def close(self):
        pass


def _run_migration_with_fake(monkeypatch, columns, orphan_ids, argv):
    import migrate_digital_twin_columns as migration

    conn = _FakeConnection(columns, orphan_ids)
    fake = types.ModuleType("psycopg2")
    fake.connect = lambda dsn: conn
    monkeypatch.setitem(sys.modules, "psycopg2", fake)
    return migration.main(argv), conn


def _is_schema_change(sql):
    low = " ".join(sql.lower().split())
    return low.startswith("alter table") or low.startswith("create index") or low.startswith("update")


def test_check_only_on_original_schema_has_no_column_reference(monkeypatch):
    rc, conn = _run_migration_with_fake(
        monkeypatch, _ORIGINAL_COLUMNS, [], ["--dsn", "x", "--check-only"]
    )
    assert rc == 0
    # No DDL or backfill during check-only.
    assert not any(_is_schema_change(sql) for sql in conn.executed)
    # The pre-DDL inspection must never reference the not-yet-created column.
    assert all("dt.component_type" not in sql.lower() for sql in conn.executed)


def test_check_only_on_partially_migrated_schema(monkeypatch):
    rc, conn = _run_migration_with_fake(
        monkeypatch, _PARTIAL_COLUMNS, [], ["--dsn", "x", "--check-only"]
    )
    assert rc == 0
    assert not any(_is_schema_change(sql) for sql in conn.executed)
    # Inspection reads information_schema, not a missing column.
    assert any("information_schema.columns" in sql.lower() for sql in conn.executed)


def test_orphan_detection_refuses_without_modifying(monkeypatch, capsys):
    rc, conn = _run_migration_with_fake(
        monkeypatch, _ORIGINAL_COLUMNS, [7, 9], ["--dsn", "x", "--check-only"]
    )
    assert rc == 2
    assert not any(_is_schema_change(sql) for sql in conn.executed)
    captured = capsys.readouterr()
    assert "Refusing" in captured.err or "REFUSING" in captured.err
    assert "[7, 9]" in captured.out


def test_orphan_detection_refuses_full_migration(monkeypatch, tmp_path):
    dump = tmp_path / "pre_migration.sql"
    dump.write_text("-- backup\n")
    rc, conn = _run_migration_with_fake(
        monkeypatch,
        _ORIGINAL_COLUMNS,
        [42],
        ["--dsn", "x", "--backup-dump", str(dump)],
    )
    assert rc == 2
    assert not any(_is_schema_change(sql) for sql in conn.executed)


def test_orphan_override_allows_check_only(monkeypatch):
    rc, conn = _run_migration_with_fake(
        monkeypatch,
        _ORIGINAL_COLUMNS,
        [7],
        ["--dsn", "x", "--check-only", "--allow-unresolved-components"],
    )
    assert rc == 0
    assert not any(_is_schema_change(sql) for sql in conn.executed)


def test_full_migration_on_original_schema_orders_ddl_before_backfill(monkeypatch, tmp_path):
    dump = tmp_path / "pre_migration.sql"
    dump.write_text("-- backup\n")
    rc, conn = _run_migration_with_fake(
        monkeypatch, _ORIGINAL_COLUMNS, [], ["--dsn", "x", "--backup-dump", str(dump)]
    )
    assert rc == 0
    normalized = [" ".join(sql.lower().split()) for sql in conn.executed]
    add_index = next(
        i for i, sql in enumerate(normalized)
        if "add column if not exists component_type" in sql
    )
    # No pre-DDL reference to the column the migration is about to create.
    assert all("dt.component_type" not in sql for sql in normalized[:add_index])
    assert any("drop not null" in sql for sql in normalized)
    assert any("create index if not exists ix_digital_twin_lookup" in sql
               for sql in normalized)
    assert any(sql.startswith("update") and "dt.component_type is null" in sql
               for sql in normalized)


# ---------------------------------------------------------------------------
# NULL timestamp ordering
# ---------------------------------------------------------------------------

def _insert_state(db, vehicle, component, *, health_score, last_updated, status="WARNING"):
    db.execute(insert(DigitalTwinState).values(
        vehicle_id=vehicle.id,
        component_id=component.id,
        component_type="Tire",
        health_score=health_score,
        degradation_rate=1.0,
        degradation_available=True,
        status=status,
        last_updated=last_updated,
    ))
    db.commit()


def test_latest_and_history_ignore_null_timestamps(db):
    vehicle, component = _pair(db, "NULL-1", "Tire", "NULL-S1")
    # Valid timestamp first (lower id), NULL timestamp second (higher id).
    _insert_state(db, vehicle, component, health_score=50.0,
                  last_updated=datetime(2026, 1, 1))
    _insert_state(db, vehicle, component, health_score=99.0, last_updated=None)

    latest = api.get_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert latest["last_updated"] == datetime(2026, 1, 1)
    assert latest["health_score"] == 50.0

    history = api.get_digital_twin_history(
        vehicle_id=vehicle.id, component_id=component.id, limit=50, db=db)
    assert history["states"][0]["last_updated"] == datetime(2026, 1, 1)
    assert history["states"][1]["last_updated"] is None


def test_equal_timestamps_use_id_desc(db):
    vehicle, component = _pair(db, "TIE-1", "Tire", "TIE-S1")
    stamp = datetime(2026, 2, 1)
    _insert_state(db, vehicle, component, health_score=10.0, last_updated=stamp)
    _insert_state(db, vehicle, component, health_score=20.0, last_updated=stamp)

    latest = api.get_digital_twin(
        vehicle_id=vehicle.id, component_id=component.id, db=db)
    assert latest["health_score"] == 20.0

    history = api.get_digital_twin_history(
        vehicle_id=vehicle.id, component_id=component.id, limit=50, db=db)
    ids = [state["id"] for state in history["states"]]
    assert ids == sorted(ids, reverse=True)
