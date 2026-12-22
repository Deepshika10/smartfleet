from datetime import datetime, timedelta, timezone
import math

import pytest

from ml.battery.battery_config import BatteryConfig
from ml.battery.battery_data import extract_battery_readings


def make_record(i: int, **overrides) -> dict:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    record = {
        "vehicle_id": 1,
        "component_id": 2,
        "component_type": "Battery",
        "timestamp": base + timedelta(hours=i),
        "charge_cycles": 100.0 + i * 0.2,
        "mileage": 5000.0 + i * 10.0,
        "state_of_charge_pct": 80.0,
        "battery_temperature_c": 25.0,
        "internal_resistance_mohm": 45.0 + i * 0.1,
        "voltage_v": 390.0,
    }
    record.update(overrides)
    return record


def test_extracts_orders_and_validates_battery_telemetry():
    records = [make_record(i) for i in range(12)]
    shuffled = [records[i] for i in [4, 0, 11, 2, 1, 3, 5, 6, 7, 8, 9, 10]]
    result = extract_battery_readings(shuffled, vehicle_id=1, component_id=2)
    assert result.status == "ok"
    assert result.accepted_count == 12
    assert result.rejected_count == 0
    assert [r.charge_cycles for r in result.readings] == sorted(r.charge_cycles for r in result.readings)
    assert result.charge_cycle_span == pytest.approx(2.2)
    assert all(r.timestamp.tzinfo is timezone.utc for r in result.readings)


def test_rejects_missing_nonfinite_out_of_range_and_non_positive_resistance():
    records = [make_record(i) for i in range(13)]
    records[0]["state_of_charge_pct"] = None
    records[1]["battery_temperature_c"] = math.nan
    records[2]["state_of_charge_pct"] = 150.0
    records[3]["internal_resistance_mohm"] = 0.0
    records[4]["component_id"] = 99
    result = extract_battery_readings(records, vehicle_id=1, component_id=2)
    assert result.rejected_count == 5
    assert "missing:state_of_charge_pct" in result.flags
    assert "invalid:battery_temperature_c" in result.flags
    assert "out_of_range:state_of_charge_pct" in result.flags
    assert "non_positive:internal_resistance_mohm" in result.flags
    assert "component_mismatch" in result.flags


def test_wrong_component_type_rejected():
    result = extract_battery_readings([make_record(i) for i in range(5)], component_type="Tire")
    assert result.status == "invalid_component"
    assert "invalid_component_type" in result.flags


def test_duplicate_and_non_monotonic_charge_cycles_flagged():
    records = [make_record(i) for i in range(12)]
    records[5]["charge_cycles"] = records[4]["charge_cycles"]
    records[8]["charge_cycles"] = records[7]["charge_cycles"] - 1.0
    result = extract_battery_readings(records)
    assert result.duplicate_charge_cycles_count >= 1
    assert result.non_monotonic_charge_cycles_count >= 1
    assert "duplicate_charge_cycles" in result.flags
    assert "non_monotonic_charge_cycles" in result.flags


def test_insufficient_count_or_span_returns_structured_status():
    few = extract_battery_readings([make_record(i) for i in range(5)])
    assert few.status == "insufficient_data"
    assert "insufficient_readings" in few.reasons

    narrow = extract_battery_readings(
        [make_record(i, charge_cycles=100.0 + i * 0.01) for i in range(12)]
    )
    assert narrow.status == "insufficient_data"
    assert "insufficient_charge_cycle_span" in narrow.reasons


def test_accepts_mileage_km_alias_from_synthetic_generator():
    records = [make_record(i) for i in range(12)]
    for record in records:
        record["mileage_km"] = record.pop("mileage")
    result = extract_battery_readings(records)
    assert result.status == "ok"
    assert result.accepted_count == 12


def test_custom_config_gates_readings():
    cfg = BatteryConfig(min_usable_readings=5, min_charge_cycle_span=0.1)
    result = extract_battery_readings([make_record(i) for i in range(6)], config=cfg)
    assert result.status == "ok"
