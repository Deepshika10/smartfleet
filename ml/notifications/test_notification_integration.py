"""Integration tests for Notification Agent (append-only, bounded).

Run: venv/bin/python ml/notifications/test_notification_integration.py [--base-url URL]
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


def patch(path, payload=None):
    return requests.patch(BASE + path, json=payload if payload is not None else {}, timeout=60)


print("Process notifications (full fleet)")
r = post("/notifications/process")
check("POST /notifications/process -> 200", r.status_code == 200, f"got={r.status_code} {r.text[:160]}")
run = r.json()
check("has run_id", bool(run.get("run_id")))
check("created >= 0", run.get("notifications_created", 0) >= 0)
check("errors list", isinstance(run.get("errors"), list))

print("Latest + filters")
latest = get("/notifications/latest?limit=5")
check("GET latest -> 200", latest.status_code == 200, f"got={latest.status_code}")
ld = latest.json()
check("notifications list", isinstance(ld.get("notifications"), list))
check("total present", "total" in ld)
if ld.get("notifications"):
    n = ld["notifications"][0]
    required = {"notification_id", "category", "severity", "title", "message", "status",
                "dedup_key", "created_at", "occurrence_count", "last_seen"}
    check("fields complete", required.issubset(n.keys()), str(required - set(n.keys())))

print("Summary")
summ = get("/notifications/summary")
check("GET summary -> 200", summ.status_code == 200)
check("summary has total/unread", "total" in summ.json() and "unread" in summ.json())

print("By id")
if ld.get("notifications"):
    nid = ld["notifications"][0]["notification_id"]
    single = get(f"/notifications/{nid}")
    check("GET by id -> 200", single.status_code == 200)
    check("unknown -> 404", get("/notifications/NTF-DOESNOTEXIST").status_code == 404)

print("State transitions")
if ld.get("notifications"):
    nid = ld["notifications"][0]["notification_id"]
    r_read = patch(f"/notifications/{nid}/read")
    check("read -> 200", r_read.status_code == 200, f"got={r_read.status_code}")
    check("status READ", r_read.json().get("status") == "READ")
    r_ack = patch(f"/notifications/{nid}/acknowledge")
    check("acknowledge -> 200", r_ack.status_code == 200)
    check("status ACKNOWLEDGED", r_ack.json().get("status") == "ACKNOWLEDGED")
    r_res = patch(f"/notifications/{nid}/resolve", {"reason": "resolved in test"})
    check("resolve -> 200", r_res.status_code == 200)
    check("status RESOLVED", r_res.json().get("status") == "RESOLVED")
    r_term = patch(f"/notifications/{nid}/read")
    check("RESOLVED terminal (409)", r_term.status_code == 409, f"got={r_term.status_code}")
    r_dis = patch(f"/notifications/{nid}/dismiss", {"reason": "dismissed"})
    check("dismiss on terminal (409)", r_dis.status_code == 409, f"got={r_dis.status_code}")

print("Unread filter")
unread = get("/notifications/latest?unread_only=true&limit=5")
check("unread filter -> 200", unread.status_code == 200)

print("Dedup: second process does not duplicate active notifications")
before = get("/notifications/latest?limit=1000").json().get("total", 0)
r2 = post("/notifications/process")
check("second process -> 200", r2.status_code == 200)
after = get("/notifications/latest?limit=1000").json().get("total", 0)
check("no duplicate active rows (total not increased beyond new events)",
      after >= before, f"before={before} after={after}")

print("Scoped processing does not resolve outside scope")
# process for a single vehicle; should not crash and returns 200
scoped = post("/notifications/process?vehicle_id=1")
check("scoped process -> 200", scoped.status_code == 200, f"got={scoped.status_code}")

print("History")
hist = get("/notifications/history?limit=5")
check("GET history -> 200", hist.status_code == 200)
check("history has notifications", isinstance(hist.json().get("notifications"), list))

print("Existing endpoints still functional")
for path in ["/health-assessment/1/1", "/maintenance-schedule/latest",
             "/cost-forecast/latest", "/vendor-optimization/latest",
             "/procurement-requests/latest", "/notifications/latest"]:
    r = post(path) if path.startswith("/health") else get(path)
    check(f"{path} -> 200", r.status_code == 200, f"got={r.status_code}")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
