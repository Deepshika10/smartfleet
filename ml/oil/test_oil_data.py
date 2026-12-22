from datetime import datetime, timedelta, timezone
import math

import pytest

from ml.oil.oil_config import OilConfig
from ml.oil.oil_data import extract_oil_readings


def make_record(i: int, **overrides) -> dict:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    record = {
        "vehicle_id": 1,
        "component_id": 2,
        "component_type": "Engine Oil",
        "timestamp": base + timedelta(hours=i),
        "engine_hours": 100.0 + i,
        "mileage": 5000.0 + i * 10.0,
        "oil_temperature_c": 95.0,
        "oil_viscosity_cst": 11.5 - i * 0.02,
        "oil_pressure_bar": 4.0,
        "oil_contamination_pct": 0.2 + i * 0.1,
    }
    record.update(overrides)
    return record


def test_extracts_orders_and_validates_oil_telemetry():
    records = [make_record(i) for i in range(12)]
    shuffled = [records[i] for i in [4, 0, 11, 2, 1, 3, 5, 6, 7, 8, 9, 10]]
    result = extract_oil_readings(shuffled, vehicle_id=1, component_id=2)
    assert result.status == "ok"
    assert result.accepted_count == 12
    assert result.rejected_count == 0
    assert [r.engine_hours for r in result.readings] == sorted(r.engine_hours for r in result.readings)
    assert result.engine_hours_span == pytest.approx(11.0)
    assert all(r.timestamp.tzinfo is timezone.utc for r in result.readings)


def test_rejects_missing_nonfinite_out_of_range_and_wrong_ids():
    records = [make_record(i) for i in range(13)]
    records[0]["oil_viscosity_cst"] = None
    records[1]["oil_temperature_c"] = math.nan
    records[2]["oil_pressure_bar"] = 99.0
    records[3]["oil_contamination_pct"] = -1.0
    records[4]["vehicle_id"] = 999
    result = extract_oil_readings(records, vehicle_id=1, component_id=2)
    assert result.rejected_count == 5
    assert "missing:oil_viscosity_cst" in result.flags
    assert "invalid:oil_temperature_c" in result.flags
    assert "out_of_range:oil_pressure_bar" in result.flags
    assert "out_of_range:oil_contamination_pct" in result.flags
    assert "vehicle_mismatch" in result.flags
    assert all(r.oil_viscosity_cst > 0 for r in result.readings)


def test_wrong_component_type_rejected():
    result = extract_oil_readings([make_record(i) for i in range(5)], component_type="Tire")
    assert result.status == "invalid_component"
    assert "invalid_component_type" in result.flags


def test_duplicate_and_non_monotonic_engine_hours_flagged():
    records = [make_record(i) for i in range(12)]
    records[5]["engine_hours"] = records[4]["engine_hours"]
    records[8]["engine_hours"] = records[7]["engine_hours"] - 2.0
    result = extract_oil_readings(records)
    assert result.duplicate_engine_hours_count >= 1
    assert result.non_monotonic_engine_hours_count >= 1
    assert "duplicate_engine_hours" in result.flags
    assert "non_monotonic_engine_hours" in result.flags


def test_insufficient_count_or_span_returns_structured_status():
    few = extract_oil_readings([make_record(i) for i in range(5)])
    assert few.status == "insufficient_data"
    assert "insufficient_readings" in few.reasons

    narrow = extract_oil_readings(
        [make_record(i, engine_hours=100.0 + i * 0.1) for i in range(12)]
    )
    assert narrow.status == "insufficient_data"
    assert "insufficient_engine_hours_span" in narrow.reasons


def test_accepts_mileage_km_alias_from_synthetic_generator():
    records = [make_record(i) for i in range(12)]
    for record in records:
        record["mileage_km"] = record.pop("mileage")
    result = extract_oil_readings(records)
    assert result.status == "ok"
    assert result.accepted_count == 12


def test_custom_config_gates_readings():
    cfg = OilConfig(min_usable_readings=5, min_engine_hours_span=2.0)
    result = extract_oil_readings([make_record(i) for i in range(6)], config=cfg)
    assert result.status == "ok"
