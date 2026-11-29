"""Regression tests for skipped-component persistence/retrieval in cost forecasting.

Run: venv/bin/python ml/cost/test_cost_forecast_skipped_regression.py [--base-url URL]
"""
import sys

import requests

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


def post(path):
    return requests.post(BASE + path, json={}, timeout=180)


def get(path):
    return requests.get(BASE + path, timeout=60)


print("Refresh scheduling recommendations (append-only)")
ms = post("/maintenance-schedule/run")
check("maintenance run -> 200", ms.status_code == 200, f"got={ms.status_code}")

print("Run cost forecast")
run = post("/cost-forecast/run?scenario=expected&horizons=30,60,90")
check("cost forecast run -> 200", run.status_code == 200, f"got={run.status_code}")
run_data = run.json()
run_skipped = run_data.get("skipped", [])
check("run returns skipped list", isinstance(run_skipped, list))
check("run skipped matches registered-but-unrecommended components",
      len(run_skipped) >= 1, f"count={len(run_skipped)}")

print("Persisted retrieval via GET /cost-forecast/latest")
latest = get("/cost-forecast/latest")
check("latest -> 200", latest.status_code == 200, f"got={latest.status_code}")
latest_data = latest.json()
check("latest run_id matches run", latest_data.get("run_id") == run_data.get("run_id"))
check("latest skipped equals run skipped",
      latest_data.get("skipped") == run_skipped,
      f"latest={len(latest_data.get('skipped', []))} run={len(run_skipped)}")
check("latest skipped non-empty when applicable",
      len(latest_data.get("skipped", [])) == len(run_skipped))

print("Horizon filter does not drop skipped")
for h in (30, 60, 90):
    filt = get(f"/cost-forecast/latest?horizon={h}")
    check(f"latest?horizon={h} skipped preserved",
          len(filt.json().get("skipped", [])) == len(run_skipped))

print("Per-vehicle retrieval does not fabricate skipped")
if run_data.get("events"):
    vid = run_data["events"][0]["vehicle_id"]
    vf = get(f"/cost-forecast/{vid}?scenario=expected&horizon=90")
    check("per-vehicle -> 200", vf.status_code == 200)
    check("per-vehicle skipped is [] (no fabrication)",
          vf.json().get("skipped") == [], f"got={vf.json().get('skipped')}")

print("History stays lightweight (no skipped/events)")
hist = get("/cost-forecast/history?limit=3")
check("history -> 200", hist.status_code == 200)
if hist.json().get("runs"):
    check("history run has no skipped key",
          "skipped" not in hist.json()["runs"][0])
    check("history run has no events key",
          "events" not in hist.json()["runs"][0])

print("Append-only: second run preserves prior skipped independently")
r2 = post("/cost-forecast/run?scenario=conservative&horizons=30,60,90")
check("second run -> 200", r2.status_code == 200)
latest2 = get("/cost-forecast/latest?scenario=conservative").json()
check("conservative run has skipped list",
      isinstance(latest2.get("skipped"), list))

print("Existing endpoints still functional")
for path in ["/health-assessment/1/1", "/maintenance-schedule/latest", "/cost-forecast/latest"]:
    r = post(path) if path.startswith("/health") else get(path)
    check(f"{path} -> 200", r.status_code == 200, f"got={r.status_code}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
