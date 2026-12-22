"""Tests for simulator/smoke_16_tick.py using a local stub API server.

Run: venv/bin/python simulator/test_smoke_16_tick.py
No production code, no database, no network beyond localhost.
"""
import copy
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for path in (PROJECT_ROOT, os.path.join(PROJECT_ROOT, "simulator")):
    if path not in sys.path:
        sys.path.insert(0, path)

import smoke_16_tick as smoke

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


PROFILES = {"LIVE-FLEET-01": "light", "LIVE-FLEET-02": "moderate",
            "LIVE-FLEET-03": "heavy", "LIVE-FLEET-04": "aggressive"}
TYPES = ["Brake Pad", "Tire", "Engine Oil", "Battery"]

FIELDS = {
    "Brake Pad": {"temperature": 70.0, "thickness": 9.0,
                  "braking_frequency": 10, "mileage": 100.0},
    "Tire": {"tread_depth_mm": 6.0, "tire_pressure_psi": 32.0,
             "tire_temperature_c": 40.0, "alignment_status": "OK",
             "mileage": 100.0},
    "Engine Oil": {"oil_temperature_c": 95.0, "oil_viscosity_cst": 11.5,
                   "oil_pressure_bar": 4.0, "oil_contamination_pct": 5.0,
                   "engine_hours": 100.0, "mileage": 100.0},
    "Battery": {"state_of_charge_pct": 80.0, "battery_temperature_c": 25.0,
                "charge_cycles": 1.0, "internal_resistance_mohm": 45.0,
                "voltage_v": 380.0, "mileage": 100.0},
}


def make_state(n_components=16, fail_on=()):
    vehicles = [{"id": 100 + i, "vehicle_id": code}
                for i, code in enumerate(sorted(PROFILES))]
    pk = {v["vehicle_id"]: v["id"] for v in vehicles}
    components, readings, nxt = [], {}, [1000]
    # Build exactly n_components entries round-robin for failure-case tests.
    wanted = []
    for code in sorted(PROFILES):
        for ctype in TYPES:
            wanted.append((code, ctype))
    wanted = wanted[:n_components]
    for i, (code, ctype) in enumerate(wanted):
        components.append({"id": 200 + i, "vehicle_id": pk[code],
                           "component_type": ctype,
                           "component_serial_number": f"X-{i}"})
    return {"vehicles": vehicles, "components": components,
            "readings": readings, "nxt": nxt, "fail_on": set(fail_on),
            "tick_posts": 0}


class Handler(BaseHTTPRequestHandler):
    state = None

    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        u = urlparse(self.path)
        q = parse_qs(u.query)
        st = Handler.state
        if u.path == "/db-test":
            return self._send({"status": "success"})
        if u.path == "/simulator/config":
            entries = []
            for c in st["components"]:
                code = next(v["vehicle_id"] for v in st["vehicles"]
                            if v["id"] == c["vehicle_id"])
                entries.append({"vehicle_id": code,
                                "component_id": c["id"],
                                "component_type": c["component_type"],
                                "profile": PROFILES[code]})
            vehicles = [{"vehicle_id": code,
                         "profile": PROFILES[code],
                         "start_thickness_mm": 9.0,
                         "start_mileage_km": 100.0,
                         "component_type": "Brake Pad",
                         "component_id": None}
                        for code in sorted(PROFILES)]
            return self._send({"vehicles": vehicles,
                               "components": entries,
                               "profiles": ["light"],
                               "scenarios": ["normal"]})
        if u.path == "/vehicles":
            return self._send(st["vehicles"])
        if u.path == "/sensor-readings":
            vid = int(q.get("vehicle_id", [0])[0])
            cid = int(q.get("component_id", [0])[0])
            return self._send(st["readings"].get((vid, cid), []))
        return self._send({"error": "nope"}, 404)

    def do_POST(self):
        st = Handler.state
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/simulator/tick":
            st["tick_posts"] += 1
            key = (payload["vehicle_id"], payload["component_id"])
            if payload["component_id"] in st["fail_on"]:
                return self._send({"detail": "boom"}, 500)
            comp = next(c for c in st["components"]
                        if c["id"] == payload["component_id"])
            rows = st["readings"].setdefault(key, [])
            reading = {"reading_id": st["nxt"][0],
                       "vehicle_id": payload["vehicle_id"],
                       "component_id": payload["component_id"],
                       "timestamp": "2026-01-01T00:00:00",
                       "reading_count": len(rows) + 1,
                       "has_enough_for_lstm": False}
            reading.update(copy.deepcopy(FIELDS[comp["component_type"]]))
            st["nxt"][0] += 1
            rows = st["readings"].setdefault(key, [])
            stored = dict(reading)
            stored["id"] = stored.pop("reading_id")
            rows.append(stored)
            return self._send(reading)
        return self._send({"error": "nope"}, 404)


def run_with(state, args):
    Handler.state = state
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        rc = smoke.main(["--base-url",
                         f"http://127.0.0.1:{srv.server_port}"] + args)
    finally:
        srv.shutdown()
    return rc


print("Stub-server tests")
st = make_state(16)
check("dry-run validates 16 without ticking",
      run_with(st, ["--dry-run", "--seed", "7"]) == 0
      and st["tick_posts"] == 0)

st = make_state(16)
check("full run verifies 16/16",
      run_with(st, ["--seed", "7"]) == 0 and st["tick_posts"] == 16)
total = sum(len(v) for v in st["readings"].values())
check("exactly 16 rows persisted", total == 16, f"total={total}")

st = make_state(15)
check("15 components fail closed with zero ticks",
      run_with(st, ["--dry-run"]) == 1 and st["tick_posts"] == 0)

st = make_state(16, fail_on={205})
rc = run_with(st, ["--seed", "7"])
check("failed tick stops the run", rc == 1)
check("stops at first failure, nothing after",
      st["tick_posts"] == 8, f"posts={st['tick_posts']}")

print("Remote-host guard")
try:
    smoke.check_db_target("http://example.com:8000", False)
    check("non-local host refused", False)
except smoke.SmokeError:
    check("non-local host refused", True)
st = make_state(16)
Handler.state = st
srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    check("loopback allowed",
          smoke.check_db_target(
              f"http://127.0.0.1:{srv.server_port}", False) is None)
finally:
    srv.shutdown()

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
