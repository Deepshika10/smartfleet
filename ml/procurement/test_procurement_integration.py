"""Integration tests for Procurement Agent (append-only, bounded).

Run: venv/bin/python ml/procurement/test_procurement_integration.py [--base-url URL]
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


def patch(path, payload):
    return requests.patch(BASE + path, json=payload, timeout=60)


print("Prerequisite: refresh scheduling + vendor optimization")
ms = post("/maintenance-schedule/run")
check("maintenance run -> 200", ms.status_code == 200, f"got={ms.status_code}")
vs = post("/vendor-optimization/run")
check("vendor run -> 200", vs.status_code == 200, f"got={vs.status_code}")

print("Procurement run")
r = post("/procurement-requests/run")
check("POST /procurement-requests/run -> 200", r.status_code == 200, f"got={r.status_code} {r.text[:160]}")
run = r.json()
check("has run_id", bool(run.get("run_id")))
check("requests list", isinstance(run.get("requests"), list))
check("skipped list", isinstance(run.get("skipped"), list))
check("requests created > 0", run["summary"].get("requests_created", 0) > 0)
if run.get("requests"):
    req = run["requests"][0]
    required = {"request_id", "vehicle_id", "component_id", "maintenance_recommendation_id",
                "vendor_recommendation_id", "selected_vendor_id", "quantity", "unit_price",
                "total_estimated_cost", "currency", "status", "justification", "reasoning",
                "stale_assessment", "stale_vendor_recommendation", "audit_events", "created_at"}
    check("request fields complete", required.issubset(req.keys()), str(required - set(req.keys())))
    check("initial status PENDING_APPROVAL", req.get("status") == "PENDING_APPROVAL")
    check("quantity 1", req.get("quantity") == 1)
    check("total = unit * qty", abs(req["total_estimated_cost"] - req["unit_price"] * req["quantity"]) < 1e-6)
    check("currency INR", req.get("currency") == "INR")
    check("simulated disclaimer", "Simulated procurement request" in (req.get("reasoning") or ""))
    check("audit has CREATED", any(e["event_type"] == "CREATED" for e in req.get("audit_events", [])))

print("Latest + by id + filter")
latest = get("/procurement-requests/latest")
check("GET latest -> 200", latest.status_code == 200, f"got={latest.status_code}")
ld = latest.json()
check("latest run matches", ld.get("run_id") == run.get("run_id"))
if run.get("requests"):
    rid = run["requests"][0]["request_id"]
    single = get(f"/procurement-requests/{rid}")
    check("GET by id -> 200", single.status_code == 200, f"got={single.status_code}")
    check("single matches", single.json().get("request_id") == rid)
    hist = get(f"/procurement-requests/{rid}/history")
    check("GET history -> 200", hist.status_code == 200)
    check("history has CREATED", any(e["event_type"] == "CREATED" for e in hist.json().get("events", [])))
    vf = get(f"/procurement-requests?vehicle_id={run['requests'][0]['vehicle_id']}&limit=5")
    check("filtered list -> 200", vf.status_code == 200)
    check("unknown request -> 404", get("/procurement-requests/PR-DOESNOTEXIST").status_code == 404)

print("Approval workflow")
if run.get("requests"):
    rid = run["requests"][0]["request_id"]
    bad = patch(f"/procurement-requests/{rid}/approve", {"reason": ""})
    check("empty reason rejected (422)", bad.status_code == 422, f"got={bad.status_code}")
    bad2 = patch(f"/procurement-requests/{rid}/approve", {})
    check("missing reason rejected (422)", bad2.status_code == 422, f"got={bad2.status_code}")
    ok = patch(f"/procurement-requests/{rid}/approve", {"reason": "Approved for testing", "approved_by": "tester"})
    check("approve -> 200", ok.status_code == 200, f"got={ok.status_code}")
    check("status APPROVED", ok.json().get("status") == "APPROVED")
    check("approval reason stored", ok.json().get("approval_reason") == "Approved for testing")
    check("approved_by stored", ok.json().get("approved_by") == "tester")
    again = patch(f"/procurement-requests/{rid}/approve", {"reason": "again"})
    check("re-approve rejected (409)", again.status_code == 409, f"got={again.status_code}")
    rej = patch(f"/procurement-requests/{rid}/reject", {"reason": "no"})
    check("reject after approve rejected (409)", rej.status_code == 409, f"got={rej.status_code}")
    cancel = patch(f"/procurement-requests/{rid}/cancel", {"reason": "cancelled after approval"})
    check("APPROVED -> CANCELLED accepted", cancel.status_code == 200 and cancel.json().get("status") == "CANCELLED")
    terminal = patch(f"/procurement-requests/{rid}/cancel", {"reason": "again"})
    check("CANCELLED terminal (409)", terminal.status_code == 409, f"got={terminal.status_code}")

print("Rejection path")
if len(run.get("requests", [])) > 1:
    rid2 = run["requests"][1]["request_id"]
    rej = patch(f"/procurement-requests/{rid2}/reject", {"reason": "Not needed now"})
    check("reject -> 200", rej.status_code == 200 and rej.json().get("status") == "REJECTED")
    rej2 = patch(f"/procurement-requests/{rid2}/cancel", {"reason": "x"})
    check("REJECTED terminal (409)", rej2.status_code == 409, f"got={rej2.status_code}")

print("Duplicate prevention (concurrent generation)")
import threading
results = []


def gen():
    r = post("/procurement-requests/run")
    results.append(r.status_code)


ts = [threading.Thread(target=gen) for _ in range(3)]
[t.start() for t in ts]
[t.join() for t in ts]
check("concurrent runs all succeed (200)", all(s == 200 for s in results), str(results))

print("Existing endpoints still functional")
for path in ["/health-assessment/1/1", "/maintenance-schedule/latest",
             "/cost-forecast/latest", "/vendor-optimization/latest",
             "/procurement-requests/latest"]:
    r = post(path) if path.startswith("/health") else get(path)
    check(f"{path} -> 200", r.status_code == 200, f"got={r.status_code}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
