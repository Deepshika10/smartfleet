from datetime import datetime, timedelta, timezone
import math
from types import SimpleNamespace

import pytest

from ml.tire.tire_config import TireConfig
from ml.tire.tire_data import extract_tire_readings


def make_record(
    i: int,
    *,
    mileage: float | None = None,
    timestamp: datetime | None = None,
    alignment: str | None = "OK",
    **overrides,
) -> dict:
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    record = {
        "vehicle_id": 1,
        "component_id": 2,
        "component_type": "Tire",
        "timestamp": timestamp if timestamp is not None else base_time + timedelta(hours=i),
        "mileage": mileage if mileage is not None else 1000.0 + i * 10.0,
        "tread_depth_mm": 8.0 - i * 0.05,
        "tire_pressure_psi": 32.0,
        "tire_temperature_c": 25.0,
        "alignment_status": alignment,
    }
    record.update(overrides)
    return record


def make_records(n: int = 12) -> list[dict]:
    return [make_record(i) for i in range(n)]


def test_extracts_only_dedicated_tire_fields_and_orders_chronologically():
    records = make_records(12)
    order = [5, 0, 11, 2, 1, 3, 4, 6, 7, 8, 9, 10]
    shuffled = [records[i] for i in order]
    result = extract_tire_readings(shuffled, vehicle_id=1, component_id=2)
    assert result.status == "ok"
    assert result.usable
    assert result.accepted_count == 12
    assert result.rejected_count == 0
    assert result.duplicate_mileage_count == 0
    assert result.duplicate_timestamp_count == 0
    assert result.non_monotonic_mileage_count == 0
    assert result.mileage_span_km == pytest.approx(110.0)
    assert [r.mileage_km for r in result.readings] == sorted(r.mileage_km for r in result.readings)
    assert all(r.timestamp.tzinfo is timezone.utc for r in result.readings)
    assert all(r.alignment_status == "OK" for r in result.readings)
    assert result.readings[0].reading_id is None


def test_does_not_fallback_to_brake_carrier_columns():
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    brake_only = [
        {
            "vehicle_id": 1,
            "component_id": 2,
            "component_type": "Tire",
            "timestamp": base_time + timedelta(hours=i),
            "mileage": 1000.0 + i * 10.0,
            # Brake carrier columns must never satisfy Tire extraction.
            "temperature": 70.0,
            "thickness": 8.0,
            "braking_frequency": 12.0,
            "alignment_status": "OK",
        }
        for i in range(12)
    ]
    result = extract_tire_readings(brake_only)
    assert result.status == "insufficient_data"
    assert result.accepted_count == 0
    assert result.rejected_count == 12
    assert "missing:tread_depth_mm" in result.flags
    assert "missing:tire_pressure_psi" in result.flags
    assert "missing:tire_temperature_c" in result.flags
    assert "insufficient_readings" in result.reasons


def test_accepts_dedicated_tire_fields_even_if_brake_columns_present():
    records = make_records(12)
    records[0]["temperature"] = 999.0
    records[0]["thickness"] = 99.0
    records[0]["braking_frequency"] = 99.0
    result = extract_tire_readings(records)
    assert result.status == "ok"
    assert result.readings[0].tread_depth_mm == 8.0
    assert result.readings[0].tire_temperature_c == 25.0


def test_missing_values_are_rejected_never_zero_filled():
    records = make_records(12)
    records[0]["tread_depth_mm"] = None
    records[1]["mileage"] = None
    result = extract_tire_readings(records)
    assert result.status == "ok"
    assert result.accepted_count == 10
    assert result.rejected_count == 2
    assert "missing:tread_depth_mm" in result.flags
    assert "missing:mileage" in result.flags
    # Accepted readings have real values; nothing was substituted with 0.
    assert all(r.tread_depth_mm > 0 for r in result.readings)


def test_missing_alignment_is_rejected_not_defaulted():
    records = make_records(11)
    records.append(make_record(12, alignment=None))
    result = extract_tire_readings(records)
    assert result.rejected_count == 1
    assert "missing:alignment_status" in result.flags
    assert result.accepted_count == 11
    assert all(r.alignment_status in {"OK", "SUSPECT", "MISALIGNED"} for r in result.readings)


def test_non_finite_and_out_of_range_values_are_rejected():
    records = make_records(12)
    records[0]["tread_depth_mm"] = math.nan
    records[1]["tire_pressure_psi"] = math.inf
    records[2]["tire_temperature_c"] = -50.0
    records[3]["mileage"] = "1000"
    result = extract_tire_readings(records)
    assert result.rejected_count == 4
    assert "invalid:tread_depth_mm" in result.flags
    assert "invalid:tire_pressure_psi" in result.flags
    assert "out_of_range:tire_temperature_c" in result.flags
    assert "invalid:mileage" in result.flags
    assert result.accepted_count == 8


def test_invalid_alignment_is_rejected():
    records = make_records(12)
    records[0]["alignment_status"] = "BENT"
    records[1]["alignment_status"] = 123
    result = extract_tire_readings(records)
    assert result.rejected_count == 2
    assert result.flags.count("invalid:alignment_status") == 1
    assert "invalid:alignment_status" in result.flags
    assert result.accepted_count == 10


def test_rejects_other_component_types_and_mismatched_ids():
    records = make_records(12)
    other = make_record(20, component_type="Brake Pad")
    wrong_vehicle = make_record(21, vehicle_id=99)
    wrong_component = make_record(22, component_id=99)
    result = extract_tire_readings(
        records + [other, wrong_vehicle, wrong_component],
        vehicle_id=1,
        component_id=2,
    )
    assert result.rejected_count == 3
    assert "non_tire_component" in result.flags
    assert "vehicle_mismatch" in result.flags
    assert "component_mismatch" in result.flags
    assert result.accepted_count == 12

    dataset_result = extract_tire_readings(records, component_type="Engine Oil")
    assert dataset_result.status == "invalid_component"
    assert dataset_result.readings == ()
    assert "invalid_component_type" in dataset_result.flags


def test_duplicate_mileage_and_timestamp_are_retained_and_flagged():
    records = make_records(12)
    records[12 - 1] = make_record(11, mileage=records[10]["mileage"])  # duplicate mileage
    records[2] = make_record(
        2, timestamp=records[1]["timestamp"]
    )  # duplicate timestamp
    result = extract_tire_readings(records)
    assert result.status == "ok"
    assert result.accepted_count == 12  # duplicates retained for diagnostics
    assert result.duplicate_mileage_count == 1
    assert result.duplicate_timestamp_count == 1
    assert "duplicate_mileage" in result.flags
    assert "duplicate_timestamp" in result.flags
    assert sum(1 for r in result.readings if r.duplicate_mileage) == 1
    assert sum(1 for r in result.readings if r.duplicate_timestamp) == 1
    # Ordered by timestamp with stable source-order tie break.
    assert result.readings[1].timestamp == result.readings[2].timestamp


def test_non_monotonic_mileage_detected():
    records = make_records(12)
    records[5]["mileage"] = records[4]["mileage"] - 5.0
    result = extract_tire_readings(records)
    assert result.accepted_count == 12
    assert result.non_monotonic_mileage_count == 1
    assert "non_monotonic_mileage" in result.flags


def test_insufficient_reading_count_and_mileage_span():
    too_few = extract_tire_readings(make_records(9))
    assert too_few.status == "insufficient_data"
    assert not too_few.usable
    assert "insufficient_readings" in too_few.reasons
    assert "insufficient_readings" in too_few.flags

    short_span_records = make_records(12)
    for i, record in enumerate(short_span_records):
        record["mileage"] = 1000.0 + i * 2.0
    short_span = extract_tire_readings(short_span_records)
    assert short_span.status == "insufficient_data"
    assert "insufficient_mileage_span" in short_span.reasons
    assert "insufficient_mileage_span" in short_span.flags
    assert short_span.mileage_span_km == pytest.approx(22.0)

    # Thresholds are configurable.
    custom = TireConfig(min_usable_readings=5, min_mileage_span_km=10.0)
    custom_result = extract_tire_readings(short_span_records[:6], config=custom)
    assert custom_result.status == "ok"


def test_naive_timestamps_are_interpreted_as_utc_and_flagged():
    base = datetime(2026, 1, 1)
    records = make_records(12)
    for i, record in enumerate(records):
        record["timestamp"] = base + timedelta(hours=i)
    result = extract_tire_readings(records)
    assert result.status == "ok"
    assert "naive_timestamp_assumed_utc" in result.flags
    assert all(r.timestamp.tzinfo is timezone.utc for r in result.readings)
    assert all(r.timestamp_was_naive for r in result.readings)
    assert result.readings[0].timestamp == datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_iso_timestamps_and_irregular_sampling_are_handled():
    records = make_records(12)
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # Irregular gaps and one UTC ISO string with Z.
    offsets = [0, 1, 5, 7, 20, 21, 50, 80, 82, 130, 131, 300]
    for record, hours in zip(records, offsets):
        record["timestamp"] = (base + timedelta(hours=hours)).isoformat().replace("+00:00", "Z")
    result = extract_tire_readings(records)
    assert result.status == "ok"
    assert [r.timestamp.hour for r in result.readings]
    assert result.timestamp_span_seconds == pytest.approx(300 * 3600)
    assert all(r.timestamp.tzinfo is timezone.utc for r in result.readings)


def test_supports_orm_like_objects_without_brake_attributes():
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    objects = [
        SimpleNamespace(
            id=i + 1,
            vehicle_id=1,
            component_id=2,
            component_type="Tire",
            timestamp=base + timedelta(hours=i),
            mileage=1000.0 + i * 10.0,
            tread_depth_mm=8.0 - i * 0.05,
            tire_pressure_psi=32.0,
            tire_temperature_c=25.0,
            alignment_status="OK",
        )
        for i in range(12)
    ]
    result = extract_tire_readings(objects)
    assert result.status == "ok"
    assert result.accepted_count == 12
    assert result.readings[0].reading_id == 1
    assert result.readings[0].vehicle_id == 1
    assert result.readings[0].component_id == 2
