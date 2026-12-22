"""Tests for Phase 4 Stage 3: Battery synthetic physics, determinism,
EFC accounting, restart continuity, and accelerated-scenario compatibility.

Run: venv/bin/python simulator/test_battery_simulator.py
Pure unit tests (no database, no API, no service integration).
Never touches live config files.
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
from simulator.fleet_simulator import (
    BATTERY_PROFILES,
    PROFILES,
    TIRE_PROFILES,
    BatteryState,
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


print("Registry")
check("Battery operational", is_operational("Battery"))
check("Battery profiles",
      get_spec("Battery").profiles == ("light", "moderate", "heavy", "aggressive"))
check("Battery telemetry fields",
      get_spec("Battery").telemetry_fields == (
          "state_of_charge_pct", "battery_temperature_c", "charge_cycles",
          "internal_resistance_mohm", "voltage_v", "mileage"))
check("Brake Pad unchanged",
      get_spec("Brake Pad").min_readings == 20 and is_operational("Brake Pad"))
check("Tire and Engine Oil unchanged",
      is_operational("Tire") and is_operational("Engine Oil"))

print("Profiles")
check("profile keys exact",
      set(BATTERY_PROFILES.keys()) == {"light", "moderate", "heavy", "aggressive"})
required = {"discharge_lo", "discharge_hi", "mileage_lo", "mileage_hi",
            "temp_offset", "age_lo", "age_hi", "load"}
profiles_ok = all(required <= set(p.keys()) for p in BATTERY_PROFILES.values())
check("profiles carry required keys", profiles_ok)
check("profiles carry no fake wear keys",
      all("wear_lo" not in p and "wear_hi" not in p
          for p in BATTERY_PROFILES.values()))


def make_battery_state(profile_name="moderate", seed=7):
    return BatteryState(
        {"start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
         "start_mileage_km": 0.0},
        copy.deepcopy(BATTERY_PROFILES[profile_name]),
        random.Random(seed), seed=seed)


print("Physics")
r0 = make_battery_state().next_reading(1, 1)
check("battery keys exact",
      set(r0.keys()) == {"vehicle_id", "component_id", "state_of_charge_pct",
                         "battery_temperature_c", "charge_cycles",
                         "internal_resistance_mohm", "voltage_v", "mileage"})
check("no foreign keys",
      not any(k in r0 for k in ("temperature", "thickness", "braking_frequency",
                                "tread_depth_mm", "alignment_status",
                                "oil_temperature_c", "engine_hours")))


def run_seq(seed, profile="moderate", n=50):
    # Mirrors the service convention: fresh state + fresh RNG seeded with
    # seed+tick_index for every tick, so restart reconstruction is exact.
    out = []
    st = {"soc": 85.0, "temp": 25.0, "cycles": 0.0, "res": 45.0,
          "volt": 410.0, "mileage": 0.0}
    for i in range(n):
        s = BatteryState(
            {"start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
             "start_mileage_km": 0.0},
            copy.deepcopy(BATTERY_PROFILES[profile]),
            random.Random(seed + i), seed=seed)
        s.state_of_charge_pct = st["soc"]
        s.battery_temperature_c = st["temp"]
        s.charge_cycles = st["cycles"]
        s.internal_resistance_mohm = st["res"]
        s.voltage_v = st["volt"]
        s.mileage = st["mileage"]
        s.tick_index = i
        r = s.next_reading(1, 1)
        out.append(r)
        st = {"soc": r["state_of_charge_pct"], "temp": r["battery_temperature_c"],
              "cycles": r["charge_cycles"], "res": r["internal_resistance_mohm"],
              "volt": r["voltage_v"], "mileage": r["mileage"]}
    return out


# Exact EFC order test: 30% - 10pt discharge = 20%, EFC += 0.10, then
# charging restores SoC toward ~92% without touching EFC.
fixed = copy.deepcopy(BATTERY_PROFILES["moderate"])
fixed.update({"discharge_lo": 10.0, "discharge_hi": 10.0})
s_exact = BatteryState({"start_soc_pct": 30.0, "start_resistance_mohm": 45.0,
                        "start_mileage_km": 0.0},
                       fixed, random.Random(1), seed=1)
s_exact.state_of_charge_pct = 30.0
r_exact = s_exact.next_reading(1, 1)
check("exact EFC increment 0.10",
      abs(r_exact["charge_cycles"] - 0.10) < 1e-9,
      f"EFC={r_exact['charge_cycles']}")
check("charging restores SoC toward ~92 without touching EFC",
      90.0 <= r_exact["state_of_charge_pct"] <= 94.0
      and abs(r_exact["charge_cycles"] - 0.10) < 1e-9,
      f"SoC={r_exact['state_of_charge_pct']} EFC={r_exact['charge_cycles']}")

check("deterministic sequences", run_seq(42) == run_seq(42))
check("different seeds differ", run_seq(42) != run_seq(43))

# Bounds and monotonicity across all profiles.
bounds_ok = True
for profile in BATTERY_PROFILES:
    seq = run_seq(11, profile, 120)
    for prev, cur in zip(seq, seq[1:]):
        bounds_ok = bounds_ok and (
            0.0 <= cur["state_of_charge_pct"] <= 100.0
            and -20.0 <= cur["battery_temperature_c"] <= 100.0
            and cur["internal_resistance_mohm"] > 0
            and cur["voltage_v"] >= 0
            and cur["charge_cycles"] >= prev["charge_cycles"] - 1e-9
            and cur["internal_resistance_mohm"] >= prev["internal_resistance_mohm"] - 1e-9
            and cur["mileage"] >= prev["mileage"] - 1e-9
        )
check("bounds + monotonicity for all profiles x 120 ticks", bounds_ok)

# Charging fires over a long horizon; SoC never collapses.
long_seq = run_seq(3, "moderate", 300)
socs = [r["state_of_charge_pct"] for r in long_seq]
check("scheduled charging keeps SoC in range",
      min(socs) >= 0.0 and max(socs) >= 85.0,
      f"min={min(socs):.1f} max={max(socs):.1f}")

# Measurable profile differences at fixed seed.
light_end = run_seq(9, "light", 80)[-1]
aggr_end = run_seq(9, "aggressive", 80)[-1]
check("profiles distinguishable",
      aggr_end["charge_cycles"] > light_end["charge_cycles"]
      and aggr_end["internal_resistance_mohm"] > light_end["internal_resistance_mohm"],
      f"light_cycles={light_end['charge_cycles']:.3f} "
      f"aggressive_cycles={aggr_end['charge_cycles']:.3f}")

# Restart reconstruction mirrors the per-tick-reseed service convention.
def service_tick(seed, count_before, persisted):
    rng = random.Random(seed + count_before)
    st = BatteryState({"start_soc_pct": 85.0, "start_resistance_mohm": 45.0,
                       "start_mileage_km": 0.0},
                      copy.deepcopy(BATTERY_PROFILES["heavy"]), rng, seed=seed)
    st.state_of_charge_pct = float(persisted["state_of_charge_pct"])
    st.battery_temperature_c = float(persisted["battery_temperature_c"])
    st.charge_cycles = float(persisted["charge_cycles"])
    st.internal_resistance_mohm = float(persisted["internal_resistance_mohm"])
    st.voltage_v = float(persisted["voltage_v"])
    st.mileage = max(0.0, float(persisted["mileage"]))
    st.tick_index = count_before
    return st.next_reading(1, 1)


seq = run_seq(9, "heavy", 30)
persisted = seq[19]
nxt_resume = service_tick(9, 20, persisted)
nxt_full = seq[20]
check("restart continues deterministically",
      abs(nxt_resume["state_of_charge_pct"] - nxt_full["state_of_charge_pct"]) < 1e-9
      and abs(nxt_resume["charge_cycles"] - nxt_full["charge_cycles"]) < 1e-9
      and abs(nxt_resume["voltage_v"] - nxt_full["voltage_v"]) < 1e-9
      and abs(nxt_resume["mileage"] - nxt_full["mileage"]) < 1e-9,
      f"resumed={nxt_resume} expected={nxt_full}")

print("Accelerated scenario compatibility")
from backend.app.services.simulator_service import _scenario_profile

tire_acc = _scenario_profile(copy.deepcopy(TIRE_PROFILES["moderate"]), "accelerated")
check("tire accelerated wear still doubles exactly",
      tire_acc["wear_lo"] == TIRE_PROFILES["moderate"]["wear_lo"] * 2.0
      and tire_acc["wear_hi"] == TIRE_PROFILES["moderate"]["wear_hi"] * 2.0
      and tire_acc["temp_offset"] == TIRE_PROFILES["moderate"]["temp_offset"] + 5.0)

from simulator.fleet_simulator import OIL_PROFILES
oil_acc = _scenario_profile(copy.deepcopy(OIL_PROFILES["moderate"]), "accelerated")
check("oil accelerated no KeyError, no fake wear keys",
      "wear_lo" not in oil_acc and "wear_hi" not in oil_acc
      and oil_acc["temp_offset"] == OIL_PROFILES["moderate"]["temp_offset"] + 5.0)

bat_acc = _scenario_profile(copy.deepcopy(BATTERY_PROFILES["moderate"]), "accelerated")
check("battery accelerated no KeyError, no fake wear keys",
      "wear_lo" not in bat_acc and "wear_hi" not in bat_acc
      and bat_acc["temp_offset"] == BATTERY_PROFILES["moderate"]["temp_offset"] + 5.0)

try:
    _scenario_profile(copy.deepcopy(PROFILES["light"]), "bogus")
    check("unknown scenario rejected", False)
except ValueError:
    check("unknown scenario rejected", True)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
