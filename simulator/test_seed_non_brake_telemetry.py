"""Offline tests for simulator/seed_non_brake_telemetry.py.

Run: venv/bin/python simulator/test_seed_non_brake_telemetry.py
No database, no HTTP, no telemetry writes. All tests exercise pure helpers.
"""
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from seed_non_brake_telemetry import (
    SeedError,
    build_manifest,
    build_plan,
    compute_span,
    expected_span,
    split_batches,
    trailing_span,
    verify_rows,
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


def make_config():
    profiles = {"LIVE-FLEET-01": "light", "LIVE-FLEET-02": "moderate",
                "LIVE-FLEET-03": "heavy", "LIVE-FLEET-04": "aggressive"}
    components = []
    cid = 5
    for vcode in sorted(profiles):
        for ctype in ("Tire", "Engine Oil", "Battery"):
            components.append({"vehicle_id": vcode, "component_id": cid,
                               "component_type": ctype,
                               "profile": profiles[vcode]})
            cid += 1
    # Brake entries must be ignored, not counted.
    for vcode in sorted(profiles):
        components.append({"vehicle_id": vcode, "component_id": 100,
                           "component_type": "Brake Pad", "profile": "light"})
    vehicles = [{"vehicle_id": v, "id": i + 1}
                for i, v in enumerate(sorted(profiles))]
    return components, vehicles


def tire_row(i, tread=8.0 - 0.01 * 0, leak=None):
    row = {"id": i, "tread_depth_mm": 8.0 - 0.01 * i,
           "tire_pressure_psi": 32.0, "tire_temperature_c": 25.0,
           "alignment_status": "OK", "mileage": 1000.0 + 3.0 * i}
    if leak:
        row.update(leak)
    return row


print("Discovery validation")
components, vehicles = make_config()
plan = build_plan(components, vehicles,
                  {"Tire": 30, "Engine Oil": 15, "Battery": 60})
check("discovers exactly 12 non-brake", len(plan) == 12)
check("brake excluded", all(p["component_type"] != "Brake Pad" for p in plan))
check("four vehicles", len({p["vehicle_code"] for p in plan}) == 4)
check("per-type ticks honored",
      all(p["planned_ticks"] == {"Tire": 30, "Engine Oil": 15, "Battery": 60}[p["component_type"]] for p in plan))

try:
    build_plan([c for c in components if c["component_type"] != "Tire"],
               vehicles, {"Tire": 30, "Engine Oil": 15, "Battery": 60})
    check("missing type rejected", False)
except SeedError:
    check("missing type rejected", True)

bad = [dict(c) for c in components]
bad[0] = dict(bad[0], profile="aggressive")
try:
    build_plan(bad, vehicles, {"Tire": 30, "Engine Oil": 15, "Battery": 60})
    check("mixed profiles rejected", False)
except SeedError:
    check("mixed profiles rejected", True)

try:
    build_plan("not-a-list", vehicles, {"Tire": 30, "Engine Oil": 15, "Battery": 60})
    check("non-list config rejected", False)
except SeedError:
    check("non-list config rejected", True)

print("Tick planning / batches")
check("split 12 by 5", split_batches(12, 5) == [5, 5, 2])
check("split exact", split_batches(10, 5) == [5, 5])
check("split zero", split_batches(0, 5) == [])
try:
    split_batches(10, 11)
    check("batch > 10 rejected", False)
except SeedError:
    check("batch > 10 rejected", True)
try:
    split_batches(-1, 5)
    check("negative ticks rejected", False)
except SeedError:
    check("negative ticks rejected", True)
check("expected span tire light 30",
      expected_span("Tire", "light", 30) == round(2.0 * 30, 3))
try:
    expected_span("Warp", "light", 5)
    check("unknown type span rejected", False)
except SeedError:
    check("unknown type span rejected", True)

print("Row validation")
rows = [tire_row(i) for i in range(12)]
ok = verify_rows(rows, "Tire", 12)
check("12 tire rows verify", ok["count"] == 12)
check("span computed", abs(ok["span"] - 33.0) < 1e-9)
check("span not met for 33km", ok["span_met"] is False)

try:
    verify_rows(rows, "Tire", 13)
    check("count mismatch rejected", False)
except SeedError:
    check("count mismatch rejected", True)

leaked = [tire_row(i) for i in range(3)]
leaked[1] = tire_row(1, leak={"thickness": 9.0})
try:
    verify_rows(leaked, "Tire", 3)
    check("foreign field rejected", False)
except SeedError:
    check("foreign field rejected", True)

missing = [tire_row(i) for i in range(3)]
missing[2] = {k: v for k, v in tire_row(2).items() if k != "tread_depth_mm"}
missing[2]["tread_depth_mm"] = None
try:
    verify_rows(missing, "Tire", 3)
    check("missing required rejected", False)
except SeedError:
    check("missing required rejected", True)

nonmono = [tire_row(i) for i in range(3)]
nonmono[2] = dict(nonmono[2], mileage=500.0)
try:
    verify_rows(nonmono, "Tire", 3)
    check("non-monotonic rejected", False)
except SeedError:
    check("non-monotonic rejected", True)

print("Span / manifest")
check("span none on empty", compute_span([], "mileage") is None)
check("span zero on single", compute_span([{"mileage": 5.0}], "mileage") == 0.0)
check("span none on non-finite",
      compute_span([{"mileage": 1.0}, {"mileage": float("nan")}],
                   "mileage") is None)
check("trailing span uses window",
      trailing_span([{"c": float(i)} for i in range(60)], "c", 50) == 49.0)
check("trailing span short history",
      trailing_span([{"c": 1.0}, {"c": 3.0}], "c", 50) == 2.0)
man = build_manifest(plan, {p["component_id"]: {
    "executed_ticks": 5, "reading_ids": [101],
    "baseline_count": 1, "final_count": 6,
    "initial_counters": {"mileage": 1.0},
    "final_counters": {"mileage": 20.0},
    "span_value": 19.0, "span_met": False} for p in plan},
    "2026-01-01T00:00:00+00:00", "2026-01-01T01:00:00+00:00", 7, "normal")
check("manifest has 12 entries", len(man["components"]) == 12)
check("manifest disclaims provenance",
      "no database-level provenance" in man["note"])
check("manifest carries seed/scenario",
      man["seed"] == 7 and man["scenario"] == "normal")
batt = [e for e in man["components"] if e["component_type"] == "Battery"][0]
check("battery target recorded", batt["battery_target_efc"] == 0.5)
check("readings_met false for 6 rows", batt["readings_met"] is False)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
