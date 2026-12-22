"""Tests for Phase 3 Engine Oil foundation: validation schema, simulator
physics, determinism, and component isolation.

Run: venv/bin/python simulator/test_engine_oil_simulator.py
Pure unit tests (no database, no API). Never touches live config files.
"""
import copy
import os
import random
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from backend.app.components.registry import get_spec, is_operational
from backend.app.schemas.engine_oil import (
    validate_engine_hours_monotonic,
    validate_engine_oil_reading,
    validate_no_engine_oil_fields,
)
from simulator.fleet_simulator import (
    OIL_PROFILES,
    EngineOilState,
)

PASS = 0
FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS: {name} {extra}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} {extra}")


print("Registry activation")
check("Engine Oil operational", is_operational("Engine Oil"))
check("Engine Oil profiles",
      get_spec("Engine Oil").profiles == ("light", "moderate", "heavy", "aggressive"))
check("Engine Oil min_readings informational (10)",
      get_spec("Engine Oil").min_readings == 10)
check("Battery operational (Phase 4)", is_operational("Battery"))
check("Battery profiles",
      get_spec("Battery").profiles == ("light", "moderate", "heavy", "aggressive"))
check("Battery min_readings informational (10)",
      get_spec("Battery").min_readings == 10)
check("Brake Pad unchanged",
      get_spec("Brake Pad").min_readings == 20 and is_operational("Brake Pad"))

print("Schema validation")
good = {
    "oil_temperature_c": 95.0, "oil_viscosity_cst": 11.5,
    "oil_pressure_bar": 4.0, "oil_contamination_pct": 5.0,
    "engine_hours": 100.0, "mileage": 5000.0,
}
cleaned, errs = validate_engine_oil_reading(dict(good))
check("valid reading accepted", cleaned is not None and errs == [])
for field in ("oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
              "oil_contamination_pct", "engine_hours", "mileage"):
    bad = dict(good)
    del bad[field]
    _, errs = validate_engine_oil_reading(bad)
    check(f"missing {field} rejected", errs == [f"missing:{field}"], str(errs))

# Boundary and zero-value acceptance.
for payload, ok in [
    ({"oil_temperature_c": -30.0}, True),
    ({"oil_temperature_c": 160.0}, True),
    ({"oil_temperature_c": -30.1}, False),
    ({"oil_temperature_c": 160.1}, False),
    ({"oil_viscosity_cst": 0.0}, True),
    ({"oil_viscosity_cst": 30.0}, True),
    ({"oil_viscosity_cst": 30.1}, False),
    ({"oil_pressure_bar": 0.0}, True),
    ({"oil_pressure_bar": 8.0}, True),
    ({"oil_pressure_bar": 8.1}, False),
    ({"oil_contamination_pct": 0.0}, True),
    ({"oil_contamination_pct": 100.0}, True),
    ({"oil_contamination_pct": 100.1}, False),
    ({"engine_hours": 0.0}, True),
    ({"mileage": 0.0}, True),
]:
    field = next(iter(payload))
    trial = dict(good)
    trial.update(payload)
    _, errs = validate_engine_oil_reading(trial)
    check(f"boundary {field}={payload[field]} {'accepted' if ok else 'rejected'}",
          (errs == []) == ok, str(errs))

# NaN / infinity / bool / negative rejection.
for field, bad_value in [
    ("oil_temperature_c", float("nan")),
    ("oil_viscosity_cst", float("inf")),
    ("oil_pressure_bar", float("-inf")),
    ("oil_contamination_pct", True),
    ("engine_hours", -1.0),
    ("mileage", -5.0),
]:
    trial = dict(good)
    trial[field] = bad_value
    _, errs = validate_engine_oil_reading(trial)
    check(f"invalid {field}={bad_value!r} rejected", errs != [], str(errs))

# Foreign-field rejection.
trial = dict(good)
trial["temperature"] = 70.0
_, errs = validate_engine_oil_reading(trial)
check("brake field rejected",
      "unexpected_field_for_engine_oil:temperature" in errs, str(errs))
trial = dict(good)
trial["tread_depth_mm"] = 6.0
_, errs = validate_engine_oil_reading(trial)
check("tire field rejected",
      "unexpected_field_for_engine_oil:tread_depth_mm" in errs, str(errs))

# Independent monotonicity.
check("hours monotonic ok",
      validate_engine_hours_monotonic(101.0, 100.0) == [])
check("hours decrease rejected",
      validate_engine_hours_monotonic(99.0, 100.0) == ["decreasing_engine_hours"])
check("hours equal accepted",
      validate_engine_hours_monotonic(100.0, 100.0) == [])

# Cross-component helper.
check("oil fields flagged on brake payload",
      validate_no_engine_oil_fields(
          {"temperature": 70.0, "oil_viscosity_cst": 11.5})
      == ["unexpected_field_for_brake:oil_viscosity_cst"])
check("clean brake payload passes",
      validate_no_engine_oil_fields({"temperature": 70.0}) == [])


def make_oil_state(profile_name="moderate", seed=7):
    return EngineOilState(
        {"start_viscosity_cst": 11.5, "start_engine_hours": 0.0,
         "start_mileage_km": 0.0},
        copy.deepcopy(OIL_PROFILES[profile_name]),
        random.Random(seed), seed=seed)


print("Simulator physics")
r0 = make_oil_state().next_reading(1, 1)
check("oil keys exact",
      set(r0.keys()) == {"vehicle_id", "component_id", "oil_temperature_c",
                         "oil_viscosity_cst", "oil_pressure_bar",
                         "oil_contamination_pct", "engine_hours", "mileage"})
check("no brake/tire keys",
      not any(k in r0 for k in ("temperature", "thickness", "braking_frequency",
                                "tread_depth_mm", "alignment_status")))


def run_seq(seed, profile="moderate", n=50):
    # Mirrors the service: fresh state + fresh RNG seeded with seed+tick_index
    # for every tick, so restart reconstruction is exact.
    out = []
    st = {"viscosity": 11.5, "contam": 0.0, "pressure": 4.0,
          "temp": 95.0, "hours": 0.0, "mileage": 0.0}
    prof = copy.deepcopy(OIL_PROFILES[profile])
    for i in range(n):
        s = EngineOilState(
            {"start_viscosity_cst": 11.5, "start_engine_hours": 0.0,
             "start_mileage_km": 0.0},
            copy.deepcopy(prof), random.Random(seed + i), seed=seed)
        s.oil_viscosity_cst = st["viscosity"]
        s.oil_contamination_pct = st["contam"]
        s.oil_pressure_bar = st["pressure"]
        s.oil_temperature_c = st["temp"]
        s.engine_hours = st["hours"]
        s.mileage = st["mileage"]
        s.tick_index = i
        r = s.next_reading(1, 1)
        out.append(r)
        st = {"viscosity": r["oil_viscosity_cst"], "contam": r["oil_contamination_pct"],
              "pressure": r["oil_pressure_bar"], "temp": r["oil_temperature_c"],
              "hours": r["engine_hours"], "mileage": r["mileage"]}
    return out


check("deterministic sequences", run_seq(42) == run_seq(42))
check("different seeds differ", run_seq(42) != run_seq(43))

# Physical bounds across all profiles and many ticks.
bounds_ok = True
for profile in OIL_PROFILES:
    for r in run_seq(11, profile, 120):
        bounds_ok = bounds_ok and (
            -30.0 <= r["oil_temperature_c"] <= 160.0
            and 0.0 <= r["oil_viscosity_cst"] <= 30.0
            and 0.0 <= r["oil_pressure_bar"] <= 8.0
            and 0.0 <= r["oil_contamination_pct"] <= 100.0
            and r["engine_hours"] >= 0 and r["mileage"] >= 0
        )
check("bounds hold for all profiles x 120 ticks", bounds_ok)

# Monotonic contamination and cumulative counters.
mono_ok = True
for profile in OIL_PROFILES:
    seq = run_seq(5, profile, 60)
    for prev, cur in zip(seq, seq[1:]):
        mono_ok = mono_ok and (
            cur["oil_contamination_pct"] >= prev["oil_contamination_pct"] - 1e-9
            and cur["engine_hours"] >= prev["engine_hours"] - 1e-9
            and cur["mileage"] >= prev["mileage"] - 1e-9
        )
check("contamination/hours/mileage monotone", mono_ok)

# Distinguishable profiles: aggressive degrades faster than light.
light_end = run_seq(9, "light", 80)[-1]
aggr_end = run_seq(9, "aggressive", 80)[-1]
check("profiles distinguishable",
      aggr_end["oil_contamination_pct"] > light_end["oil_contamination_pct"]
      and aggr_end["oil_viscosity_cst"] < light_end["oil_viscosity_cst"],
      f"light={light_end['oil_contamination_pct'], light_end['oil_viscosity_cst']} "
      f"aggressive={aggr_end['oil_contamination_pct'], aggr_end['oil_viscosity_cst']}")

# Restart reconstruction mirrors the service (fresh state, seed+count RNG).
def service_tick(seed, count_before, persisted):
    from simulator.fleet_simulator import EngineOilState as _ES
    rng = random.Random(seed + count_before)
    st = _ES({"start_viscosity_cst": 11.5, "start_engine_hours": 0.0,
              "start_mileage_km": 0.0},
             copy.deepcopy(OIL_PROFILES["heavy"]), rng, seed=seed)
    st.oil_viscosity_cst = float(persisted["oil_viscosity_cst"])
    st.oil_contamination_pct = float(persisted["oil_contamination_pct"])
    st.oil_pressure_bar = float(persisted["oil_pressure_bar"])
    st.oil_temperature_c = float(persisted["oil_temperature_c"])
    st.engine_hours = float(persisted["engine_hours"])
    st.mileage = max(0.0, float(persisted["mileage"]))
    st.tick_index = count_before
    return st.next_reading(1, 1)


seq = run_seq(9, "heavy", 30)
persisted = seq[19]
nxt_resume = service_tick(9, 20, persisted)
nxt_full = seq[20]
check("restart continues deterministically",
      abs(nxt_resume["oil_viscosity_cst"] - nxt_full["oil_viscosity_cst"]) < 1e-9
      and abs(nxt_resume["oil_contamination_pct"] - nxt_full["oil_contamination_pct"]) < 1e-9
      and abs(nxt_resume["engine_hours"] - nxt_full["engine_hours"]) < 1e-9
      and abs(nxt_resume["mileage"] - nxt_full["mileage"]) < 1e-9,
      f"resumed={nxt_resume} expected={nxt_full}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
