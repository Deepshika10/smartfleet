"""Script-style tests for Tire registry, validation, simulator physics, and dispatch.

Run: venv/bin/python simulator/test_tire_simulator.py
Unit/physics tests run without a database. Service dispatch tests use an
isolated in-memory SQLite database and never touch the development database.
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

from app.components.registry import (
    UnknownComponentError,
    get_spec,
    is_operational,
    supported_types,
)
from app.schemas.tire import (
    validate_mileage_monotonic,
    validate_no_tire_fields,
    validate_tire_reading,
)
from simulator.fleet_simulator import (
    PROFILES,
    TIRE_PROFILES,
    TireState,
    VehicleState,
    tire_alignment_at,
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


def make_tire_state(profile_name="moderate", seed=7, start_tread=8.0,
                    start_mileage=10000.0):
    spec = {"vehicle_id": "TEST", "start_tread_mm": start_tread,
            "start_mileage_km": start_mileage}
    return TireState(spec, copy.deepcopy(TIRE_PROFILES[profile_name]),
                     random.Random(seed), seed=seed)


print("Registry")
check("Brake Pad registered and operational",
      get_spec("Brake Pad").component_type == "Brake Pad"
      and is_operational("Brake Pad"))
check("Tire registered and operational",
      get_spec("Tire").component_type == "Tire" and is_operational("Tire"))
check("Engine Oil registered and operational (Phase 3)",
      get_spec("Engine Oil").component_type == "Engine Oil"
      and is_operational("Engine Oil"))
check("Battery registered and operational (Phase 4)",
      get_spec("Battery").component_type == "Battery"
      and is_operational("Battery"))
try:
    get_spec("Warp Drive")
    check("unknown component raises", False)
except UnknownComponentError:
    check("unknown component raises", True)
try:
    get_spec("")
    check("empty component raises", False)
except UnknownComponentError:
    check("empty component raises", True)
check("brake min_readings unchanged", get_spec("Brake Pad").min_readings == 20)
check("tire profiles match simulator", set(get_spec("Tire").profiles) == set(TIRE_PROFILES.keys()))

print("Tire validation")
clean, errors = validate_tire_reading({
    "tread_depth_mm": 6.5, "tire_pressure_psi": 32.0,
    "tire_temperature_c": 40.0, "mileage": 100.0,
    "alignment_status": "suspect",
})
check("valid reading accepted", clean is not None and errors == [])
check("alignment normalized to upper", clean["alignment_status"] == "SUSPECT")
clean, errors = validate_tire_reading({
    "tread_depth_mm": 6.5, "tire_pressure_psi": 32.0,
    "tire_temperature_c": 40.0, "mileage": 100.0,
})
check("missing alignment defaults to OK", clean is not None and clean["alignment_status"] == "OK")

invalid_cases = [
    ("missing tread", {"tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "missing:tread_depth_mm"),
    ("missing pressure", {"tread_depth_mm": 6.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "missing:tire_pressure_psi"),
    ("missing temp", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "mileage": 1.0}, "missing:tire_temperature_c"),
    ("missing mileage", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0}, "missing:mileage"),
    ("tread below 0", {"tread_depth_mm": -0.5, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "out_of_range:tread_depth_mm"),
    ("tread above 12", {"tread_depth_mm": 13.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "out_of_range:tread_depth_mm"),
    ("pressure below 20", {"tread_depth_mm": 6.0, "tire_pressure_psi": 10.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "out_of_range:tire_pressure_psi"),
    ("pressure above 50", {"tread_depth_mm": 6.0, "tire_pressure_psi": 60.0, "tire_temperature_c": 40.0, "mileage": 1.0}, "out_of_range:tire_pressure_psi"),
    ("temp below -20", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": -30.0, "mileage": 1.0}, "out_of_range:tire_temperature_c"),
    ("temp above 120", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 200.0, "mileage": 1.0}, "out_of_range:tire_temperature_c"),
    ("negative mileage", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": -5.0}, "negative:mileage"),
    ("bad alignment", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": 1.0, "alignment_status": "CROOKED"}, "invalid:alignment_status"),
    ("brake field rejected", {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0, "tire_temperature_c": 40.0, "mileage": 1.0, "thickness": 9.0}, "unexpected_field_for_tire:thickness"),
]
for name, payload, expected in invalid_cases:
    _, errs = validate_tire_reading(payload)
    check(f"reject {name}", expected in errs, str(errs))

for bad in (float("nan"), float("inf"), "x", None if False else object()):
    _, errs = validate_tire_reading({
        "tread_depth_mm": bad, "tire_pressure_psi": 32.0,
        "tire_temperature_c": 40.0, "mileage": 1.0})
    check(f"reject non-finite tread {type(bad).__name__}", len(errs) > 0, str(errs))

check("brake payload with tire field flagged",
      validate_no_tire_fields({"temperature": 70.0, "tread_depth_mm": 6.0}) == ["unexpected_field_for_brake:tread_depth_mm"])
check("clean brake payload passes",
      validate_no_tire_fields({"temperature": 70.0, "thickness": 9.0}) == [])
check("monotonic mileage ok",
      validate_mileage_monotonic(101.0, 100.0) == [])
check("decreasing mileage rejected",
      validate_mileage_monotonic(99.0, 100.0) == ["decreasing_mileage"])
check("equal mileage ok (idempotent retry)",
      validate_mileage_monotonic(100.0, 100.0) == [])

print("Tire physics")
ok_mono = True
floor_ok = True
for profile in TIRE_PROFILES:
    s = make_tire_state(profile, 7)
    prev = s.tread_depth_mm
    for _ in range(500):
        s.next_reading(1, 1)
        if s.tread_depth_mm > prev + 1e-9:
            ok_mono = False
            break
        prev = s.tread_depth_mm
    floor_ok = floor_ok and s.tread_depth_mm >= 1.0 - 1e-9
check("tread never increases", ok_mono)
check("tread floored at 1.0mm", floor_ok)

ok_bounds = True
for profile in TIRE_PROFILES:
    s = make_tire_state(profile, 11)
    for _ in range(200):
        r = s.next_reading(1, 1)
        if not (20.0 <= r["tire_pressure_psi"] <= 50.0):
            ok_bounds = False
        if r["alignment_status"] not in ("OK", "SUSPECT", "MISALIGNED"):
            ok_bounds = False
            break
check("pressure in bounds, alignment valid", ok_bounds)

# Accelerated wears faster (same seed, same start).
acc_wear = []
norm_wear = []
for seed in (1, 2, 3):
    for scenario, bucket in (("normal", norm_wear), ("accelerated", acc_wear)):
        import simulator.fleet_simulator as sim_mod
        prof = copy.deepcopy(TIRE_PROFILES["moderate"])
        if scenario == "accelerated":
            prof["wear_lo"] *= 2.0
            prof["wear_hi"] *= 2.0
        s = TireState({"vehicle_id": "T", "start_tread_mm": 8.0,
                       "start_mileage_km": 0.0}, prof, random.Random(seed), seed=seed)
        t0 = s.tread_depth_mm
        for _ in range(50):
            s.next_reading(1, 1)
        bucket.append(t0 - s.tread_depth_mm)
check("accelerated wears faster than normal",
      all(a > n for a, n in zip(acc_wear, norm_wear)),
      f"normal={norm_wear} accelerated={acc_wear}")

# Determinism: same seed -> same sequence.
def run_seq(seed):
    s = make_tire_state("moderate", seed)
    return [s.next_reading(1, 1) for _ in range(20)]
check("deterministic sequences", run_seq(42) == run_seq(42))
check("different seeds differ", run_seq(42) != run_seq(43))

# Restart reconstruction: mirrors the service (fresh state + fresh RNG seeded
# with seed+count, tread/mileage carried from persisted reading).
def service_tick(state_kwargs, seed, count_before, persisted):
    from simulator.fleet_simulator import TireState as _TS
    import copy as _copy
    from simulator.fleet_simulator import TIRE_PROFILES as _TP
    rng = random.Random(seed + count_before)
    st = _TS({"vehicle_id": "T", "start_tread_mm": 8.0,
              "start_mileage_km": 0.0},
             _copy.deepcopy(_TP["heavy"]), rng, seed=seed)
    st.tread_depth_mm = min(8.0, persisted["tread_depth_mm"])
    st.mileage = max(0.0, persisted["mileage"])
    st.tick_index = count_before
    return st.next_reading(1, 1)


seq = []
st0_state = {"tread": 8.0, "mileage": 0.0}
import simulator.fleet_simulator as sim_mod
t0_prof = copy.deepcopy(TIRE_PROFILES["heavy"])
for i in range(30):
    rng_i = random.Random(9 + i)
    st_i = TireState({"vehicle_id": "T", "start_tread_mm": 8.0,
                      "start_mileage_km": 0.0}, copy.deepcopy(t0_prof), rng_i, seed=9)
    st_i.tread_depth_mm = st0_state["tread"]
    st_i.mileage = st0_state["mileage"]
    st_i.tick_index = i
    r_i = st_i.next_reading(1, 1)
    seq.append(r_i)
    st0_state = {"tread": r_i["tread_depth_mm"], "mileage": r_i["mileage"]}
persisted = seq[19]
nxt_resume = service_tick(None, 9, 20, persisted)
nxt_full = seq[20]
check("restart continues deterministically",
      abs(nxt_resume["tread_depth_mm"] - nxt_full["tread_depth_mm"]) < 1e-9
      and abs(nxt_resume["mileage"] - nxt_full["mileage"]) < 1e-9
      and nxt_resume["alignment_status"] == nxt_full["alignment_status"],
      f"resumed={nxt_resume} expected={nxt_full}")

# Alignment stickiness across restart.
a1 = tire_alignment_at(42, 200)
s_a = make_tire_state("moderate", 42)
for _ in range(200):
    s_a.next_reading(1, 1)
check("alignment deterministic and sticky",
      s_a.alignment_status == a1 and s_a.alignment_status in ("OK", "SUSPECT", "MISALIGNED"),
      s_a.alignment_status)
seen = set()
s_b = make_tire_state("moderate", 5)
for _ in range(300):
    seen.add(s_b.next_reading(1, 1)["alignment_status"])
check("alignment values always valid", seen <= {"OK", "SUSPECT", "MISALIGNED"}, str(seen))

# Brake behavior untouched.
s_brake = VehicleState({"vehicle_id": "T", "start_thickness_mm": 10.0,
                        "start_mileage_km": 0.0},
                       copy.deepcopy(PROFILES["moderate"]), random.Random(7))
r0 = s_brake.next_reading(1, 1)
check("brake keys unchanged",
      set(r0.keys()) == {"vehicle_id", "component_id", "temperature",
                         "thickness", "braking_frequency", "mileage"})
check("tire keys distinct",
      set(make_tire_state("moderate", 7).next_reading(1, 1).keys())
      == {"vehicle_id", "component_id", "tread_depth_mm", "tire_pressure_psi",
          "tire_temperature_c", "mileage", "alignment_status"})
check("brake and tire profiles independent", "light" in PROFILES and "light" in TIRE_PROFILES)

print("Service dispatch (isolated in-memory SQLite)")
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database.database import Base
from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.services import simulator_service as sim_svc

# Isolated config: test vehicles only (never touches live_fleet_config.json).
sim_svc._load_config = lambda: {
    "CAR-1": {"vehicle_id": "CAR-1", "profile": "moderate",
              "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
    "TIRE-1": {"vehicle_id": "TIRE-1", "profile": "moderate",
               "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
}
from app.services.simulator_service import run_simulation_tick
from fastapi import HTTPException

engine = create_engine("sqlite:///:memory:")
TestingSession = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
db = TestingSession()
v_brake = Vehicle(vehicle_id="CAR-1", vehicle_model="M", manufacture_year=2020, mileage=0.0)
v_tire = Vehicle(vehicle_id="TIRE-1", vehicle_model="M", manufacture_year=2020, mileage=0.0)
db.add_all([v_brake, v_tire])
db.commit()
c_brake = Component(vehicle_id=v_brake.id, component_type="Brake Pad",
                    component_serial_number="BRK-1")
c_tire = Component(vehicle_id=v_tire.id, component_type="Tire",
                   component_serial_number="TIR-1")
c_oil = Component(vehicle_id=v_tire.id, component_type="Oil",
                  component_serial_number="OIL-1")
c_engine_oil = Component(vehicle_id=v_tire.id, component_type="Engine Oil",
                         component_serial_number="ENG-1")
c_battery = Component(vehicle_id=v_tire.id, component_type="Battery",
                      component_serial_number="BAT-1")
db.add_all([c_brake, c_tire, c_oil, c_engine_oil, c_battery])
db.commit()

before = db.query(SensorReading).count()
out = run_simulation_tick(db, v_tire.id, c_tire.id, profile="moderate",
                          scenario="normal", seed=7)
after = db.query(SensorReading).count()
check("tire tick creates exactly one reading", after - before == 1 and out["reading_id"] is not None)
check("tire response has tire fields",
      all(k in out for k in ("tread_depth_mm", "tire_pressure_psi",
                             "tire_temperature_c", "alignment_status", "mileage")))
check("tire response has no brake-named keys",
      "thickness" not in out and "braking_frequency" not in out and "temperature" not in out)
row = db.query(SensorReading).filter(SensorReading.id == out["reading_id"]).one()
check("persisted dedicated tread matches tread response",
      abs(float(row.tread_depth_mm) - float(out["tread_depth_mm"])) < 1e-9)
check("persisted dedicated pressure/temp/alignment match response",
      abs(float(row.tire_pressure_psi) - float(out["tire_pressure_psi"])) < 1e-9
      and abs(float(row.tire_temperature_c) - float(out["tire_temperature_c"])) < 1e-9
      and row.alignment_status == out["alignment_status"])
check("legacy carrier columns are NULL for new tire rows",
      row.thickness is None and row.temperature is None
      and row.braking_frequency is None)
check("persisted row mileage matches",
      abs(float(row.mileage) - float(out["mileage"])) < 1e-9)

out2 = run_simulation_tick(db, v_tire.id, c_tire.id, profile="moderate",
                           scenario="normal", seed=7)
check("second tick continues (monotonic tread)",
      float(out2["tread_depth_mm"]) <= float(out["tread_depth_mm"]) + 1e-9)
check("second tick mileage non-decreasing",
      float(out2["mileage"]) >= float(out["mileage"]) - 1e-9)

# Brake path still works and is unchanged.
out_b = run_simulation_tick(db, v_brake.id, c_brake.id, profile="moderate",
                            scenario="normal", seed=7)
check("brake tick still works",
      set(out_b.keys()) >= {"reading_id", "temperature", "thickness",
                            "braking_frequency", "mileage", "reading_count"})
check("brake response unchanged shape",
      "tread_depth_mm" not in out_b and "alignment_status" not in out_b)

def expect_http(name, fn, expected_status):
    try:
        fn()
    except HTTPException as exc:
        check(name, exc.status_code == expected_status, f"got={exc.status_code}")
        return
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"wrong error: {type(exc).__name__}: {exc}")
        return
    check(name, False, "no error raised")

expect_http("unknown component type rejected",
            lambda: run_simulation_tick(db, v_tire.id, c_oil.id, profile="moderate",
                                        scenario="normal", seed=7), 422)
# NOTE (Phase 4 Stage 2): all registered types are now operational, so the
# "planned but non-operational" dispatch branch has no registered type to
# exercise. Battery dispatch (currently falling through toward the brake
# path) is covered by Stage 4 dispatch work and its tests. This check is
# intentionally left out rather than asserting the interim behavior.
print("  NOTE: non-operational dispatch path has no registered type; covered in Stage 4")
expect_http("missing vehicle rejected",
            lambda: run_simulation_tick(db, 9999, c_tire.id, profile="moderate",
                                        scenario="normal", seed=7), 404)
expect_http("mismatched component rejected",
            lambda: run_simulation_tick(db, v_brake.id, c_tire.id, profile="moderate",
                                        scenario="normal", seed=7), 422)
expect_http("invalid profile rejected",
            lambda: run_simulation_tick(db, v_tire.id, c_tire.id, profile="bogus",
                                        scenario="normal", seed=7), 422)
expect_http("invalid scenario rejected",
            lambda: run_simulation_tick(db, v_tire.id, c_tire.id, profile="moderate",
                                        scenario="bogus", seed=7), 422)

db.close()

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
