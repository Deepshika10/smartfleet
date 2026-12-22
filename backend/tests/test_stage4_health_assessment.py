"""Stage 4 tests: generalized Health Assessment + Digital Twin overview.

Isolation: every test uses an in-memory SQLite database and never touches the
development database. PostgreSQL migration execution is not exercised here; the
migration's check-only behavior and statement ordering are tested with a fake
``psycopg2`` connection (no real DDL).
"""

import json
import os
import sys
import types
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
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
from app.models.health_assessment import HealthAssessment  # noqa: E402
from app.models.sensor_reading import SensorReading  # noqa: E402
from app.models.vehicle import Vehicle  # noqa: E402

import app.main as api  # noqa: E402
from app.services import health_service  # noqa: E402
from app.services import maintenance_service  # noqa: E402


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
        vehicle_id=name, vehicle_model="M", manufacture_year=2020, mileage=0.0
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


def _add_tire_readings(db, vehicle, component, count=12, step=0.1):
    base = datetime(2026, 1, 1)
    for i in range(count):
        db.add(SensorReading(
            vehicle_id=vehicle.id,
            component_id=component.id,
            timestamp=base + timedelta(hours=i),
            tread_depth_mm=round(8.0 - step * i, 6),
            tire_pressure_psi=32.0,
            tire_temperature_c=25.0,
            alignment_status="OK",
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
            oil_temperature_c=95.0,
            oil_viscosity_cst=11.5,
            oil_pressure_bar=4.0,
            oil_contamination_pct=round(1.0 + 0.05 * i, 6),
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
# Non-Brake assessments: health + prediction + native units
# ---------------------------------------------------------------------------

def test_tire_assessment_uses_stage1_and_native_km_unit(db):
    vehicle, component = _pair(db, "T-1", "Tire", "T-S1")
    _add_tire_readings(db, vehicle, component)

    result = health_service.assess_vehicle_component(db, vehicle.id, component.id)

    assert result["component_type"] == "Tire"
    assert result["predicted_rul_unit"] == "km"
    assert result["health_status"] in ("HEALTHY", "GOOD", "WARNING", "CRITICAL")
    assert result["health"]["health_score"] is not None
    assert result["digital_twin"]["present"] is False  # no persisted twin yet
    assert "digital_twin_state_missing" in result["data_gaps"]
    # Degradation is honest: known unit, availability explicit.
    assert result["degradation"]["unit"] == "mm/1000km"

    # Persisted through the existing model, with additive columns populated.
    row = db.query(HealthAssessment).filter(
        HealthAssessment.id == result["assessment_id"]).one()
    assert row.component_id == component.id
    assert row.confidence == result["confidence"]
    assert row.predicted_rul_unit == "km"
    assert row.health_context is not None
    ctx = json.loads(row.health_context)
    assert ctx["component_type"] == "Tire"
    assert "health" in ctx and "prediction" in ctx


def test_engine_oil_and_battery_units_are_preserved(db):
    oil_v, oil_c = _pair(db, "O-1", "Engine Oil", "O-S1")
    _add_oil_readings(db, oil_v, oil_c)
    oil = health_service.assess_vehicle_component(db, oil_v.id, oil_c.id)
    assert oil["component_type"] == "Engine Oil"
    assert oil["predicted_rul_unit"] == "engine_hours"

    bat_v, bat_c = _pair(db, "B-1", "Battery", "B-S1")
    _add_battery_readings(db, bat_v, bat_c)
    bat = health_service.assess_vehicle_component(db, bat_v.id, bat_c.id)
    assert bat["component_type"] == "Battery"
    assert bat["predicted_rul_unit"] == "charge_cycles"


def test_insufficient_data_non_brake_does_not_fabricate(db):
    vehicle, component = _pair(db, "T-EMPTY", "Tire", "T-EMPTY-S1")

    result = health_service.assess_vehicle_component(db, vehicle.id, component.id)

    assert result["health_status"] == "INSUFFICIENT_DATA"
    assert result["health"]["health_score"] is None
    assert result["predicted_rul"] is None
    assert result["uncertainty"] is None
    assert result["confidence"] is None
    assert result["failure_probability"] is None
    assert result["predicted_rul_unit"] == "km"
    assert result["digital_twin"]["health_score"] is None

    row = db.query(HealthAssessment).filter(
        HealthAssessment.id == result["assessment_id"]).one()
    assert row.predicted_rul is None
    assert row.digital_twin_health_score is None
    assert row.confidence is None  # honest NULL, not a fabricated label


def test_non_brake_assessment_integrates_persisted_twin(db):
    vehicle, component = _pair(db, "T-TWIN", "Tire", "T-TWIN-S1")
    _add_tire_readings(db, vehicle, component)
    db.add(DigitalTwinState(
        vehicle_id=vehicle.id,
        component_id=component.id,
        component_type="Tire",
        health_score=42.0,
        degradation_rate=None,
        degradation_available=False,
        status="WARNING",
        health_confidence="MEDIUM",
        last_updated=datetime(2026, 1, 2),
    ))
    db.commit()

    result = health_service.assess_vehicle_component(db, vehicle.id, component.id)
    assert result["digital_twin"]["present"] is True
    assert result["digital_twin"]["health_score"] == 42.0
    assert result["digital_twin"]["status"] == "WARNING"
    assert "digital_twin_state_missing" not in result["data_gaps"]


def test_association_and_unsupported_type_validation(db):
    vehicle, tire = _pair(db, "T-ASSOC", "Tire", "T-ASSOC-S1")
    other_v, _ = _pair(db, "T-ASSOC-2", "Tire", "T-ASSOC-S2")

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        health_service.assess_vehicle_component(db, other_v.id, tire.id)
    assert exc.value.status_code == 422

    # Unsupported component type is rejected (no cross-component data mixing).
    tr_v, tr_c = _pair(db, "X-1", "Transmission", "X-S1")
    with pytest.raises(HTTPException) as exc2:
        health_service.assess_vehicle_component(db, tr_v.id, tr_c.id)
    assert exc2.value.status_code == 422


def test_brake_still_requires_prediction_chain(db):
    """Brake Pad behavior is unchanged: no LSTM/failure prereqs -> 422."""
    vehicle, component = _pair(db, "BRK-REG", "Brake Pad", "BRK-REG-S1")
    db.add(SensorReading(
        vehicle_id=vehicle.id, component_id=component.id,
        timestamp=datetime(2026, 1, 1), temperature=60.0, thickness=8.0,
        braking_frequency=10.0, mileage=0.0,
    ))
    db.commit()

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        health_service.assess_vehicle_component(db, vehicle.id, component.id)
    assert exc.value.status_code == 422
    # Brake still follows its legacy prerequisite chain (twin -> LSTM -> failure)
    # and is never routed through the non-Brake Stage 1/Stage 2 path.
    assert "Digital Twin" in exc.value.detail or "uncertainty" in exc.value.detail


# ---------------------------------------------------------------------------
# Maintenance unit guard
# ---------------------------------------------------------------------------

def test_maintenance_does_not_treat_native_units_as_days():
    assessment = types.SimpleNamespace(
        predicted_rul=500.0,
        lower_bound=450.0,
        uncertainty=50.0,
        upper_bound=550.0,
        predicted_rul_unit="km",
    )
    fields, note = maintenance_service._rul_fields_for_scheduling(assessment)
    assert fields == {
        "predicted_rul": None,
        "lower_bound": None,
        "uncertainty": None,
        "upper_bound": None,
    }
    assert note == "rul_native_unit:km"

    # Brake Pad (days / legacy None) passes through unchanged.
    for unit in ("days", None):
        assessment.predicted_rul_unit = unit
        fields, note = maintenance_service._rul_fields_for_scheduling(assessment)
        assert fields["predicted_rul"] == 500.0
        assert note is None


# ---------------------------------------------------------------------------
# Vehicle-level Digital Twin overview
# ---------------------------------------------------------------------------

def test_digital_twin_overview_structure_and_missing_state(db):
    vehicle, brake = _pair(db, "OV-1", "Brake Pad", "OV-BRK")
    _, tire = _pair(db, "OV-1b", "Tire", "OV-TIR")
    # Put the Tire on the same vehicle as the Brake for a real overview.
    tire.vehicle_id = vehicle.id
    db.commit()
    _, battery = _pair(db, "OV-1c", "Battery", "OV-BAT")
    battery.vehicle_id = vehicle.id
    db.commit()

    db.add(DigitalTwinState(
        vehicle_id=vehicle.id, component_id=brake.id, component_type="Brake Pad",
        health_score=82.5, degradation_rate=0.0012, status="HEALTHY",
        health_confidence="HIGH",
        health_context=json.dumps({
            "health_status": "HEALTHY",
            "degradation": {"available": True, "value": 0.0012,
                            "metric": "thickness", "unit": "mm/km",
                            "basis": "legacy_brake_formula"},
            "health_indicators": [], "abnormal_flags": ["temperature_high"],
            "data_sufficiency": {"accepted_count": 5},
        }),
        last_updated=datetime(2026, 1, 3),
    ))
    db.add(DigitalTwinState(
        vehicle_id=vehicle.id, component_id=tire.id, component_type="Tire",
        health_score=None, degradation_rate=None, degradation_available=False,
        status="INSUFFICIENT_DATA", health_confidence=None,
        last_updated=datetime(2026, 1, 3),
    ))
    db.commit()

    overview = api.get_digital_twin_overview(vehicle_id=vehicle.id, db=db)

    assert overview["vehicle_id"] == vehicle.id
    assert overview["component_count"] == 3
    assert battery.id in overview["missing_component_ids"]

    by_id = {entry["component_id"]: entry for entry in overview["components"]}

    brake_entry = by_id[brake.id]
    assert brake_entry["has_state"] is True
    assert brake_entry["component_type"] == "Brake Pad"
    assert brake_entry["health_score"] == 82.5
    assert brake_entry["health_status"] == "HEALTHY"
    assert brake_entry["health_confidence"] == "HIGH"
    assert brake_entry["degradation"]["unit"] == "mm/km"
    assert brake_entry["abnormal_flags"] == ["temperature_high"]
    assert brake_entry["data_sufficiency"] == {"accepted_count": 5}

    tire_entry = by_id[tire.id]
    assert tire_entry["has_state"] is True
    assert tire_entry["status"] == "INSUFFICIENT_DATA"
    assert tire_entry["health_score"] is None  # honest, not zero
    assert tire_entry["degradation"]["available"] is False

    missing_entry = by_id[battery.id]
    assert missing_entry["has_state"] is False
    assert missing_entry["health_score"] is None
    assert missing_entry["degradation"]["reason"] == "no_digital_twin_state"


def test_digital_twin_overview_missing_vehicle_404(db):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        api.get_digital_twin_overview(vehicle_id=999999, db=db)
    assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# Migration (fake psycopg2; no real DDL)
# ---------------------------------------------------------------------------

_ORIGINAL_COLUMNS = {
    "id": ("integer", "NO"),
    "vehicle_id": ("integer", "NO"),
    "component_id": ("integer", "NO"),
    "health_status": ("character varying", "NO"),
    "urgency": ("text", "NO"),
    "confidence": ("character varying", "NO"),
    "predicted_rul": ("double precision", "YES"),
    "uncertainty": ("double precision", "YES"),
    "lower_bound": ("double precision", "YES"),
    "upper_bound": ("double precision", "YES"),
    "failure_probability": ("double precision", "YES"),
    "risk_level": ("character varying", "YES"),
    "digital_twin_health_score": ("double precision", "YES"),
    "digital_twin_status": ("character varying", "YES"),
    "most_influential_feature": ("character varying", "YES"),
    "shap_explanation": ("text", "YES"),
    "summary": ("text", "NO"),
    "data_gaps": ("text", "YES"),
    "conflict_flags": ("text", "YES"),
    "created_at": ("timestamp without time zone", "YES"),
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
            self._rows = [("PostgreSQL 16.0",)]
        elif "to_regclass" in low:
            self._rows = [("present",)]
        elif "information_schema.columns" in low:
            self._rows = [
                (name, dtype, nullable)
                for name, (dtype, nullable) in self.conn.columns.items()
            ]
        elif low.startswith("select count(*)") and "predicted_rul is not null" in low:
            self._rows = [(0,)]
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
    def __init__(self, columns):
        self.columns = columns
        self.executed = []
        self.autocommit = False

    def cursor(self):
        return _FakeCursor(self)

    def close(self):
        pass


def _run_fake(monkeypatch, columns, argv):
    import migrate_health_assessment_columns as migration

    conn = _FakeConnection(columns)
    fake = types.ModuleType("psycopg2")
    fake.connect = lambda dsn: conn
    monkeypatch.setitem(sys.modules, "psycopg2", fake)
    return migration.main(argv), conn


def _is_schema_change(sql):
    low = " ".join(sql.lower().split())
    return (low.startswith("alter table") or low.startswith("create index")
            or low.startswith("update"))


def test_migration_check_only_original_schema_no_changes(monkeypatch):
    rc, conn = _run_fake(
        monkeypatch, _ORIGINAL_COLUMNS, ["--dsn", "x", "--check-only"])
    assert rc == 0
    assert not any(_is_schema_change(sql) for sql in conn.executed)


def test_migration_adds_columns_before_backfill_and_relaxes_confidence(monkeypatch, tmp_path):
    dump = tmp_path / "pre.sql"
    dump.write_text("-- backup\n")
    rc, conn = _run_fake(
        monkeypatch, _ORIGINAL_COLUMNS,
        ["--dsn", "x", "--backup-dump", str(dump)])
    assert rc == 0
    normalized = [" ".join(sql.lower().split()) for sql in conn.executed]

    add_unit = next(i for i, sql in enumerate(normalized)
                    if "add column if not exists predicted_rul_unit" in sql)
    add_ctx = next(i for i, sql in enumerate(normalized)
                   if "add column if not exists health_context" in sql)
    backfill = next(i for i, sql in enumerate(normalized)
                    if sql.startswith("update") and "predicted_rul_unit = 'days'" in sql)
    assert add_unit < backfill and add_ctx < backfill
    assert any("drop not null" in sql and "confidence" in sql for sql in normalized)
    assert any("predicted_rul_unit = 'days'" in sql
               and "c.component_type = 'brake pad'" in sql for sql in normalized)


def test_migration_refuses_without_backup_proof(monkeypatch):
    import migrate_health_assessment_columns as migration

    assert migration.main(["--dsn", "x"]) == 2
