"""Integration tests for Vendor Optimization Agent (append-only, bounded).

Run: venv/bin/python ml/vendor/test_vendor_optimization_integration.py [--base-url URL]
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


print("Prerequisite: refresh maintenance recommendations")
ms = post("/maintenance-schedule/run")
check("maintenance run -> 200", ms.status_code == 200, f"got={ms.status_code}")

print("Vendor optimization run")
r = post("/vendor-optimization/run")
check("POST /vendor-optimization/run -> 200", r.status_code == 200, f"got={r.status_code} {r.text[:160]}")
run = r.json()
check("has run_id", bool(run.get("run_id")))
check("currency INR", run.get("currency") == "INR")
check("summary present", isinstance(run.get("summary"), dict))
check("recommendations list", isinstance(run.get("recommendations"), list))
check("skipped list", isinstance(run.get("skipped"), list))
check("vendor_issues list", isinstance(run.get("vendor_issues"), list))
check("components processed > 0", run["summary"].get("components_processed", 0) > 0)
check("vendors recommended > 0", run["summary"].get("vendors_recommended", 0) > 0)

if run.get("recommendations"):
    rec = run["recommendations"][0]
    required = {"vendor_recommendation_id", "run_id", "vehicle_id", "component_id",
                "component_type", "maintenance_priority", "best_vendor",
                "ranked_vendors", "score_breakdown", "reasoning", "status", "created_at"}
    check("response fields complete", required.issubset(rec.keys()), str(required - set(rec.keys())))
    check("best vendor present", rec.get("best_vendor") is not None)
    check("ranked vendors non-empty", len(rec.get("ranked_vendors", [])) >= 1)
    check("ranking non-increasing by score",
          [v["score"] for v in rec["ranked_vendors"]] == sorted([v["score"] for v in rec["ranked_vendors"]], reverse=True))
    check("status RECOMMENDED", rec.get("status") == "RECOMMENDED")
    check("advisory disclaimer in reasoning", "Advisory only" in (rec.get("reasoning") or ""))
    check("currency not in vendor price? price numeric", isinstance(rec["best_vendor"].get("price"), (int, float)))

print("Latest + per-pair + history")
latest = get("/vendor-optimization/latest")
check("GET latest -> 200", latest.status_code == 200, f"got={latest.status_code}")
ld = latest.json()
check("latest run matches", ld.get("run_id") == run.get("run_id"))
if run.get("recommendations"):
    first = run["recommendations"][0]
    vp = get(f"/vendor-optimization/{first['vehicle_id']}/{first['component_id']}")
    check("per-pair -> 200", vp.status_code == 200, f"got={vp.status_code}")
    check("per-pair returns row", len(vp.json().get("recommendations", [])) >= 1)
    vh = get(f"/vendor-optimization/{first['vehicle_id']}/{first['component_id']}?history=true")
    check("history param -> 200", vh.status_code == 200)
check("unknown vehicle -> 404", get("/vendor-optimization/999999/1").status_code == 404)

hist = get("/vendor-optimization/history?limit=5")
check("GET history -> 200", hist.status_code == 200)
check("history has runs", hist.json().get("count", 0) >= 1)

print("Append-only history")
r2 = post("/vendor-optimization/run")
check("second run -> 200", r2.status_code == 200, f"got={r2.status_code}")
run2 = r2.json()
check("different run_id", run2.get("run_id") != run.get("run_id"))
check("second run adds rows", run2["summary"]["vendors_recommended"] >= 1)

print("Existing endpoints still functional")
for path in ["/health-assessment/1/1", "/maintenance-schedule/latest", "/cost-forecast/latest", "/vendor-optimization/latest"]:
    r = post(path) if path.startswith("/health") else get(path)
    check(f"{path} -> 200", r.status_code == 200, f"got={r.status_code}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
