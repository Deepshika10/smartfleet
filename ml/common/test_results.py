import json
import math

import numpy as np

from ml.common.results import build_envelope, insufficient_envelope, to_jsonable
from ml.common.telemetry import is_finite_number, parse_utc_timestamp


def test_to_jsonable_converts_numpy_and_nonfinite():
    payload = {
        "a": np.int64(3),
        "b": np.float64(2.5),
        "c": np.float64(math.nan),
        "d": np.bool_(True),
        "e": [np.float64(1.0)],
    }
    converted = to_jsonable(payload)
    assert converted == {"a": 3, "b": 2.5, "c": None, "d": True, "e": [1.0]}
    json.dumps(converted)


def test_insufficient_envelope_has_null_prediction_and_no_interval():
    env = insufficient_envelope(
        component_type="Tire",
        unit="km",
        data_sufficiency={"accepted_count": 2},
        quality_flags=["insufficient_readings"],
        reasons=["insufficient_readings"],
        model={"name": "m", "version": "v"},
        explanation={"summary": "no data"},
    )
    assert env["status"] == "insufficient_data"
    assert env["prediction_available"] is False
    assert env["prediction_value"] is None
    assert env["interval"] is None
    assert env["data_provenance"] == "persisted_vehicle_telemetry"
    assert "synthetic csv" in env["synthetic_data_caveat"].lower()
    json.dumps(env)


def test_build_envelope_ok_exposes_interval_and_explanation():
    env = build_envelope(
        component_type="Tire",
        status="ok",
        prediction_value=1200.0,
        unit="km",
        interval={"level": 0.95, "lower": 1000.0, "upper": 1400.0},
        data_sufficiency={"accepted_count": 12},
        quality_flags=[],
        reasons=[],
        model={"name": "tire", "version": "v2"},
        explanation={"summary": "ok"},
    )
    assert env["prediction_available"] is True
    assert env["prediction_value"] == 1200.0
    assert env["interval"]["lower"] == 1000.0
    assert env["uses_generated_training_data"] is False


def test_telemetry_helpers():
    assert is_finite_number(1) is True
    assert is_finite_number(True) is False
    assert is_finite_number(math.inf) is False
    assert is_finite_number("1") is False

    naive, err, was_naive = parse_utc_timestamp("2026-01-01T00:00:00")
    assert err is None and was_naive is True
    assert naive is not None and naive.tzinfo is not None

    aware, err2, was_naive2 = parse_utc_timestamp("2026-01-01T00:00:00Z")
    assert err2 is None and was_naive2 is False
    assert aware is not None and aware.utcoffset().total_seconds() == 0

    bad, err3, _ = parse_utc_timestamp("not-a-date")
    assert bad is None and err3 == "invalid:timestamp"
