"""Integration tests for the Maintenance Scheduling Agent API.

Uses the running FastAPI server (append-only). Bounded: performs two fleet runs
and status transitions on the rows it creates; never deletes data.

Run: venv/bin/python ml/maintenance/test_scheduling_integration.py [--base-url URL]
"""
import sys
from datetime import datetime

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
    return requests.post(BASE + path, json=payload if payload is not None else {}, timeout=120)


def get(path):
    return requests.get(BASE + path, timeout=60)


def patch(path, payload):
    return requests.patch(BASE + path, json=payload, timeout=60)


print("Existing endpoints still functional")
for path in ["/digital-twin/1/1", "/maintenance-schedule/latest"]:
    r = get(path)
    check(f"GET {path} -> 200", r.status_code == 200, f"got={r.status_code}")

print("Fleet run")
r1 = post("/maintenance-schedule/run")
check("POST /maintenance-schedule/run -> 200", r1.status_code == 200, f"got={r1.status_code} {r1.text[:120]}")
run1 = r1.json()
check("run has run_id", bool(run1.get("run_id")))
recs1 = run1.get("recommendations", [])
check("recommendations produced", len(recs1) >= 1, f"count={len(recs1)}")
check("skipped list present", isinstance(run1.get("skipped"), list), f"count={len(run1.get('skipped', []))}")
check("summary present", set(run1.get("summary", {})) == {"URGENT", "HIGH", "MEDIUM", "LOW", "MONITOR"})

required = {"recommendation_id", "vehicle_id", "component_id", "priority",
            "recommended_action", "maintenance_window", "reasoning", "confidence",
            "evidence", "status", "created_at", "disclaimer", "stale_assessment"}
if recs1:
    check("response fields complete", required.issubset(recs1[0].keys()),
          str(sorted(required - set(recs1[0].keys()))))
    check("new recommendations are PENDING", all(r["status"] == "PENDING" for r in recs1))
    check("rank positions are 1..N", [r["rank_position"] for r in recs1] == list(range(1, len(recs1) + 1)))
    prio = [r["priority_rank"] for r in recs1]
    check("ranking is non-decreasing by band", prio == sorted(prio))
    check("safety disclaimer present", all("Decision support only" in (r["disclaimer"] or "") for r in recs1))
    check("URGENT wording is advisory",
          all("qualified personnel" in r["recommended_action"] for r in recs1 if r["priority"] == "URGENT"))

print("Latest and per-pair retrieval")
latest = get("/maintenance-schedule/latest").json()
check("latest run matches", latest.get("run_id") == run1.get("run_id"))
if recs1:
    first = recs1[0]
    rp = get(f"/maintenance-schedule/{first['vehicle_id']}/{first['component_id']}")
    check("per-pair retrieval -> 200", rp.status_code == 200, f"got={rp.status_code}")
    check("per-pair returns latest row", rp.json()["recommendations"][0]["recommendation_id"] == first["recommendation_id"])
    rh = get(f"/maintenance-schedule/{first['vehicle_id']}/{first['component_id']}?history=true")
    check("history retrieval -> 200", rh.status_code == 200)
check("unknown vehicle -> 404", get("/maintenance-schedule/999999/1").status_code == 404)

print("Append-only history")
snapshot = {r["recommendation_id"]: (r["status"], r["created_at"], r["priority"]) for r in recs1}
r2 = post("/maintenance-schedule/run")
run2 = r2.json()
check("second run has new run_id", run2.get("run_id") and run2.get("run_id") != run1.get("run_id"))
recs2 = run2.get("recommendations", [])
check("second run adds new rows", all(r["recommendation_id"] not in snapshot for r in recs2))
unchanged = True
if recs1:
    hist = get(f"/maintenance-schedule/{recs1[0]['vehicle_id']}/{recs1[0]['component_id']}?history=true").json()
    for r in hist["recommendations"]:
        rid = r["recommendation_id"]
        if rid in snapshot:
            if (r["status"], r["created_at"], r["priority"]) != snapshot[rid]:
                unchanged = False
check("previous-run rows unchanged", unchanged)

print("Status transitions (atomic validation)")
if recs1:
    rid = recs1[0]["recommendation_id"]
    bad = patch(f"/maintenance-schedule/{rid}/status", {"status": "COMPLETED"})
    check("PENDING -> COMPLETED rejected (409)", bad.status_code == 409, f"got={bad.status_code}")
    bad2 = patch(f"/maintenance-schedule/{rid}/status", {"status": "PENDING"})
    check("invalid status value rejected (422)", bad2.status_code == 422, f"got={bad2.status_code}")
    ok = patch(f"/maintenance-schedule/{rid}/status", {"status": "APPROVED"})
    check("PENDING -> APPROVED accepted", ok.status_code == 200 and ok.json()["status"] == "APPROVED")
    again = patch(f"/maintenance-schedule/{rid}/status", {"status": "APPROVED"})
    check("repeated APPROVED rejected (409)", again.status_code == 409, f"got={again.status_code}")
    done = patch(f"/maintenance-schedule/{rid}/status", {"status": "COMPLETED"})
    check("APPROVED -> COMPLETED accepted", done.status_code == 200 and done.json()["status"] == "COMPLETED")
    terminal = patch(f"/maintenance-schedule/{rid}/status", {"status": "CANCELLED"})
    check("COMPLETED is terminal (409)", terminal.status_code == 409, f"got={terminal.status_code}")
check("unknown recommendation -> 404",
      patch("/maintenance-schedule/999999999/status", {"status": "APPROVED"}).status_code == 404)

print("Staleness controls")
r3 = post("/maintenance-schedule/run?stale_seconds=1&grace_seconds=0")
check("custom thresholds accepted", r3.status_code == 200, f"got={r3.status_code}")
if r3.ok and r3.json().get("recommendations"):
    check("aggressive threshold marks stale", any(r["stale_assessment"] for r in r3.json()["recommendations"]))

print("Prediction pipeline untouched")
for path in ["/health-assessment/1/1", "/failure-probability/1/1", "/predict-lstm/1/1"]:
    check(f"POST {path} -> 200", post(path).status_code == 200)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
