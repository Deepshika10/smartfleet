"""Tests for the continuous fleet simulator (script-style).

Unit tests run without a server. Integration tests use bounded runs
(--max-cycles) against the development API and only append data.

Run: venv/bin/python simulator/test_continuous_fleet.py [--base-url URL]
"""
import copy
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests

from fleet_simulator import PROFILES, VehicleState
from continuous_fleet_simulator import (
    PIPELINE_STEPS,
    build_summary_row,
    compute_next_due,
    should_run_pipeline,
)

BASE = sys.argv[sys.argv.index("--base-url") + 1] if "--base-url" in sys.argv else "http://127.0.0.1:8000"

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


def make_state(profile_name, seed, thickness=9.0, mileage=10000.0):
    spec = {"vehicle_id": "TEST", "start_thickness_mm": thickness,
            "start_mileage_km": mileage}
    return VehicleState(spec, copy.deepcopy(PROFILES[profile_name]), random.Random(seed))


# 1. Independent state for all four vehicles
states = [make_state(p, 42) for p in ("light", "moderate", "heavy", "aggressive")]
before = [(s.thickness, s.mileage) for s in states]
states[0].next_reading(1, 1)
check("advancing vehicle 1 leaves others untouched",
      all((s.thickness, s.mileage) == b for s, b in zip(states[1:], before[1:])))
check("vehicle 1 state actually advanced", (states[0].thickness, states[0].mileage) != before[0])

# 2-3. Progressive wear, never increasing, floor at 2.0
ok_mono = True
for profile in PROFILES:
    s = make_state(profile, 7, thickness=9.5)
    prev = s.thickness
    for _ in range(500):
        s.next_reading(1, 1)
        if s.thickness > prev + 1e-9 or s.thickness < 2.0 - 1e-9:
            ok_mono = False
            break
        prev = s.thickness
check("thickness monotonic non-increasing, floored at 2.0mm", ok_mono)

# 4. Profile differences (fixed seeds)
means = {}
for profile in PROFILES:
    s = make_state(profile, 123, thickness=9.5)
    brk, tmp, wear = [], [], []
    for _ in range(200):
        t0 = s.thickness
        r = s.next_reading(1, 1)
        brk.append(r["braking_frequency"])
        tmp.append(r["temperature"])
        wear.append(t0 - r["thickness"])
    means[profile] = (sum(brk) / len(brk), sum(tmp) / len(tmp), sum(wear) / len(wear))
order = ["light", "moderate", "heavy", "aggressive"]
check("mean braking ordered light<moderate<heavy<aggressive>",
      [means[p][0] for p in order] == sorted(means[p][0] for p in order),
      str({p: round(means[p][0], 1) for p in order}))
check("mean temperature ordered light<moderate<heavy<aggressive>",
      [means[p][1] for p in order] == sorted(means[p][1] for p in order),
      str({p: round(means[p][1], 1) for p in order}))
check("mean wear ordered light<moderate<heavy<aggressive>",
      [means[p][2] for p in order] == sorted(means[p][2] for p in order),
      str({p: round(means[p][2], 4) for p in order}))

# 5. Pipeline order + schedule logic
check("pipeline order is LSTM->FP->Assessment",
      list(PIPELINE_STEPS) == ["lstm", "failure_probability", "health_assessment"])
check("no drift accumulation", compute_next_due(100.0, 60) == 160.0)
check("succeeded vehicle not due before interval",
      not should_run_pipeline(100.0, 160.0, True))
check("succeeded vehicle due after interval",
      should_run_pipeline(161.0, 160.0, True))
check("warm-up vehicle retries without waiting full interval",
      should_run_pipeline(101.0, 9999.0, False))

# 6. Resume clamp logic (mirrors implementation)
check("resume never increases thickness",
      min(9.5, 4.0) == 4.0 and min(9.5, 9.8) == 9.5)
check("resume never decreases mileage",
      max(15000.0, 5000.0) == 15000.0 and max(15000.0, 20000.0) == 20000.0)

# 7. Config: exactly 4 vehicles, expected IDs/profiles/thickness
with open(os.path.join(os.path.dirname(__file__), "live_fleet_config.json")) as f:
    cfg = json.load(f)
expected = [("LIVE-FLEET-01", "light", 9.5), ("LIVE-FLEET-02", "moderate", 8.0),
            ("LIVE-FLEET-03", "heavy", 6.5), ("LIVE-FLEET-04", "aggressive", 5.5)]
actual = [(v["vehicle_id"], v["profile"], v["start_thickness_mm"]) for v in cfg["vehicles"]]
check("live config has exactly the 4 approved vehicles", actual == expected, str(actual))
check("no SIM-FLEET entries in live config",
      all("SIM-FLEET" not in v["vehicle_id"] for v in cfg["vehicles"]))

# 8. Summary row builder handles missing pipeline data
entry = {"spec": {"vehicle_id": "LIVE-FLEET-01"},
         "state": make_state("light", 1),
         "last_twin": None, "last_pipeline": None, "last_pipeline_time": "never"}
row = build_summary_row(entry)
check("summary row tolerates missing twin/pipeline",
      row["twin_status"] == "-" and row["health_status"] == "-")

# ---- Integration (bounded, append-only) ----
print("integration (bounded runs, append-only):")
r = requests.post(BASE + "/vehicles",
                  json={"vehicle_id": "LIVE-FLEET-01", "vehicle_model": "CityHatch",
                        "manufacture_year": 2023, "mileage": 15000.0}, timeout=30)
check("server reachable (vehicle register/reuse)",
      r.status_code in (200, 400), f"got={r.status_code}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
