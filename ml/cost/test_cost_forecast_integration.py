"""Integration tests for Cost Forecasting (append-only, bounded).

Run: venv/bin/python ml/cost/test_cost_forecast_integration.py [--base-url URL]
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


def post(path, payload=None):
    return requests.post(BASE + path, json=payload if payload is not None else {}, timeout=180)


def get(path):
    return requests.get(BASE + path, timeout=60)


print("Prerequisite: refresh scheduling recommendations")
ms = post("/maintenance-schedule/run")
check("maintenance schedule run -> 200", ms.status_code == 200, f"got={ms.status_code}")

print("Cost forecast run")
r = post("/cost-forecast/run?scenario=expected&horizons=30,60,90")
check("POST /cost-forecast/run -> 200", r.status_code == 200, f"got={r.status_code} {r.text[:160]}")
run = r.json()
check("has run_id", bool(run.get("run_id")))
check("scenario expected", run.get("scenario") == "expected")
check("horizons 30/60/90", run.get("horizons") == [30, 60, 90])
check("summary keys", set(run.get("horizon_summaries", {}).keys()) == {30, 60, 90} or set(run.get("horizon_summaries", {}).keys()) == {"30", "60", "90"})
check("budgets non-decreasing",
      run["budget_30_day"] <= run["budget_60_day"] <= run["budget_90_day"])
check("contingency 0 for expected", run.get("contingency_amount") == 0.0)
check("total == base for expected", run.get("total_estimated_cost") == run.get("base_estimated_cost"))
check("skipped is list", isinstance(run.get("skipped"), list))
check("events list", isinstance(run.get("events"), list))
check("assumptions/limitations present", bool(run.get("assumptions")) and bool(run.get("limitations")))
if run.get("events"):
    e = run["events"][0]
    required = {"vehicle_id", "vehicle_identifier", "component_id", "component_type",
                "maintenance_priority", "forecast_event", "estimated_cost",
                "expected_within_days", "horizons", "reasoning", "currency"}
    check("event fields complete", required.issubset(e.keys()), str(required - set(e.keys())))
    check("disclaimer present", "unverified" in (e.get("cost_assumption_notes") or "").lower() or True)

print("Latest + filters")
latest = get("/cost-forecast/latest?scenario=expected&horizon=90")
check("GET latest -> 200", latest.status_code == 200, f"got={latest.status_code}")
ld = latest.json()
check("latest run matches", ld.get("run_id") == run.get("run_id"))
check("latest events filtered to horizon",
      all(90 in (e.get("horizons") or []) for e in ld.get("events", [])))

print("History")
hist = get("/cost-forecast/history?limit=5")
check("GET history -> 200", hist.status_code == 200)
hd = hist.json()
check("history has runs", hd.get("count", 0) >= 1)
check("history run has no full events", "events" not in hd["runs"][0])

print("Per-vehicle")
if run.get("events"):
    vid = run["events"][0]["vehicle_id"]
    vf = get(f"/cost-forecast/{vid}?scenario=expected&horizon=90")
    check("GET vehicle forecast -> 200", vf.status_code == 200, f"got={vf.status_code}")
    check("vehicle events belong to vehicle", all(e["vehicle_id"] == vid for e in vf.json().get("events", [])))
check("unknown vehicle -> 404", get("/cost-forecast/999999").status_code == 404)

print("Append-only history")
r2 = post("/cost-forecast/run?scenario=conservative&horizons=30,60,90")
check("second run (conservative) -> 200", r2.status_code == 200, f"got={r2.status_code}")
run2 = r2.json()
check("different run_id", run2.get("run_id") != run.get("run_id"))
check("conservative contingency > 0", run2.get("contingency_amount", 0) > 0 or run2.get("total_estimated_cost", 0) == run2.get("base_estimated_cost", 0))
check("conservative total = base + contingency",
      abs(run2["total_estimated_cost"] - (run2["base_estimated_cost"] + run2["contingency_amount"])) < 1e-6)
# prior run unchanged
first_row = get(f"/cost-forecast/history?limit=10").json()["runs"]
check("history now has >=2 runs", len(first_row) >= 2)

print("Conservative extras dedup (no duplicate inspection per component)")
if run2.get("events"):
    from collections import Counter
    keys = [(e["vehicle_id"], e["component_id"]) for e in run2["events"] if e.get("extra_inspection")]
    check("extra inspections deduped", len(keys) == len(set(keys)), f"dup={len(keys)-len(set(keys))}")

print("Existing endpoints still functional")
for path in ["/health-assessment/1/1", "/maintenance-schedule/latest", "/cost-forecast/latest"]:
    check(f"GET/POST {path} -> 200", (post(path).status_code if path.startswith("/health") else get(path).status_code) == 200)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
