"""Multi-vehicle brake-pad fleet simulator (one-shot, reproducible).

Uses existing SmartFleet APIs exclusively. No database writes bypassing the API,
no model or endpoint modifications. Re-runs reuse existing vehicles/components
(matched on unique natural keys) and append sensor readings.

Modes:
  --dry-run        Print plan only, send no requests.
  --skip-pipeline  Register + ingest readings only (no twin/predict/assess).
  (default)        Full pipeline per vehicle, sequentially.

Examples:
  python simulator/fleet_simulator.py --dry-run
  python simulator/fleet_simulator.py --skip-pipeline --seed 7
  python simulator/fleet_simulator.py --seed 7
"""

import argparse
import copy
import json
import os
import random
import sys

import requests

CONFIG_DEFAULT = os.path.join(os.path.dirname(__file__), "fleet_config.json")

# Profiles extend the physics of simulator/brake_pad_simulator.py:
#   braking ~ randint(lo, hi)
#   temperature = 60 + braking * 1.2 + temp_offset + uniform(-5, 5)
#   thickness -= uniform(wear_lo, wear_hi)  (floored at 2.0 mm, never increases)
#   mileage += uniform(mileage_lo, mileage_hi)
PROFILES = {
    "light": {
        "braking_lo": 5, "braking_hi": 10,
        "wear_lo": 0.003, "wear_hi": 0.008,
        "mileage_lo": 1.0, "mileage_hi": 3.0,
        "temp_offset": 0.0,
    },
    "moderate": {
        "braking_lo": 8, "braking_hi": 25,
        "wear_lo": 0.005, "wear_hi": 0.020,
        "mileage_lo": 1.0, "mileage_hi": 5.0,
        "temp_offset": 0.0,
    },
    "heavy": {
        "braking_lo": 18, "braking_hi": 35,
        "wear_lo": 0.015, "wear_hi": 0.035,
        "mileage_lo": 3.0, "mileage_hi": 8.0,
        "temp_offset": 5.0,
    },
    "aggressive": {
        "braking_lo": 25, "braking_hi": 45,
        "wear_lo": 0.030, "wear_hi": 0.060,
        "mileage_lo": 4.0, "mileage_hi": 10.0,
        "temp_offset": 10.0,
    },
}

MIN_THICKNESS_MM = 2.0
TIMEOUT_S = 30


class FleetError(Exception):
    pass


class VehicleState:
    """Independent per-vehicle mutable sensor state (never shared)."""

    def __init__(self, spec, profile, rng):
        self.spec = spec
        self.profile = profile
        self.rng = rng
        self.temperature = 70.0
        self.thickness = float(spec["start_thickness_mm"])
        self.braking_frequency = 10
        self.mileage = float(spec["start_mileage_km"])

    def next_reading(self, vehicle_pk, component_pk):
        p = self.profile
        braking = self.rng.randint(p["braking_lo"], p["braking_hi"])
        temperature = 60 + braking * 1.2 + p["temp_offset"] + self.rng.uniform(-5, 5)
        self.thickness = max(MIN_THICKNESS_MM, self.thickness - self.rng.uniform(p["wear_lo"], p["wear_hi"]))
        self.mileage += self.rng.uniform(p["mileage_lo"], p["mileage_hi"])
        self.braking_frequency = braking
        self.temperature = temperature
        return {
            "vehicle_id": vehicle_pk,
            "component_id": component_pk,
            "temperature": round(temperature, 2),
            "thickness": round(self.thickness, 2),
            "braking_frequency": braking,
            "mileage": round(self.mileage, 2),
        }


def api_post(base_url, path, payload):
    try:
        resp = requests.post(base_url + path, json=payload, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise FleetError(f"POST {path} connection error: {exc}")
    return resp


def api_get(base_url, path):
    try:
        resp = requests.get(base_url + path, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise FleetError(f"GET {path} connection error: {exc}")
    if resp.status_code != 200:
        raise FleetError(f"GET {path} failed: {resp.status_code} {resp.text}")
    try:
        return resp.json()
    except ValueError:
        raise FleetError(f"GET {path} returned non-JSON response")


def _is_duplicate(resp):
    if resp.status_code != 400:
        return False
    try:
        detail = str(resp.json().get("detail", ""))
    except ValueError:
        return False
    return "already exists" in detail.lower()


def resolve_or_create_vehicle(base_url, spec, dry_run=False):
    if dry_run:
        return None
    payload = {
        "vehicle_id": spec["vehicle_id"],
        "vehicle_model": spec.get("vehicle_model", "FleetSim"),
        "manufacture_year": spec.get("manufacture_year", 2022),
        "mileage": spec.get("start_mileage_km", 20000.0),
    }
    resp = api_post(base_url, "/vehicles", payload)
    if resp.status_code == 200:
        data = resp.json()["vehicle"]
        print(f"  Vehicle {spec['vehicle_id']}: created (db id={data['id']})")
        return int(data["id"])
    if _is_duplicate(resp):
        for v in api_get(base_url, "/vehicles"):
            if v.get("vehicle_id") == spec["vehicle_id"]:
                print(f"  Vehicle {spec['vehicle_id']}: reused existing (db id={v['id']}). "
                      f"WARNING: new readings will be APPENDED to its history.")
                return int(v["id"])
        raise FleetError(f"Vehicle {spec['vehicle_id']} reported as duplicate but not found via GET /vehicles")
    raise FleetError(f"POST /vehicles failed for {spec['vehicle_id']}: {resp.status_code} {resp.text}")


def resolve_or_create_component(base_url, vehicle_pk, spec, dry_run=False):
    serial = f"BRK-{spec['vehicle_id']}"
    if dry_run:
        return None
    payload = {
        "vehicle_id": vehicle_pk,
        "component_type": "Brake Pad",
        "component_serial_number": serial,
    }
    resp = api_post(base_url, "/components", payload)
    if resp.status_code == 200:
        data = resp.json()["component"]
        print(f"  Component {serial}: created (db id={data['id']})")
        return int(data["id"])
    if _is_duplicate(resp):
        for c in api_get(base_url, "/components"):
            if c.get("component_serial_number") == serial:
                if int(c["vehicle_id"]) != int(vehicle_pk):
                    raise FleetError(f"Component {serial} belongs to vehicle {c['vehicle_id']}, "
                                     f"expected {vehicle_pk}")
                print(f"  Component {serial}: reused existing (db id={c['id']})")
                return int(c["id"])
        raise FleetError(f"Component {serial} reported as duplicate but not found via GET /components")
    raise FleetError(f"POST /components failed for {serial}: {resp.status_code} {resp.text}")


def post_expect_ok(base_url, path, payload, label):
    resp = api_post(base_url, path, payload)
    if resp.status_code != 200:
        raise FleetError(f"{label} failed: {resp.status_code} {resp.text}")
    try:
        return resp.json()
    except ValueError:
        raise FleetError(f"{label} returned non-JSON response")


def run_pipeline_for_vehicle(base_url, vehicle_pk, component_pk, spec, state, num_readings, skip_pipeline):
    result = {
        "vehicle_id": spec["vehicle_id"], "vehicle_pk": vehicle_pk,
        "component_serial": f"BRK-{spec['vehicle_id']}", "component_pk": component_pk,
        "profile": spec["profile"], "num_readings": num_readings,
        "status": "ok", "detail": "",
    }
    readings = [state.next_reading(vehicle_pk, component_pk) for _ in range(num_readings)]
    for r in readings:
        post_expect_ok(base_url, "/sensor-readings", r, "sensor ingestion")
    print(f"  Ingested {len(readings)} readings "
          f"(thickness {readings[0]['thickness']} -> {readings[-1]['thickness']} mm)")
    if skip_pipeline:
        result["detail"] = "ingestion only"
        return result

    if num_readings < 20:
        # Insufficient-data scenario: twin update works, LSTM must refuse,
        # health assessment must report the missing prerequisite.
        post_expect_ok(base_url, f"/digital-twin/update/{vehicle_pk}/{component_pk}", {},
                       "digital twin update")
        lstm_resp = api_post(base_url, f"/predict-lstm/{vehicle_pk}/{component_pk}", {})
        result["lstm_expected_failure"] = f"{lstm_resp.status_code}"
        health_resp = api_post(base_url, f"/health-assessment/{vehicle_pk}/{component_pk}", {})
        if health_resp.status_code == 422:
            result["status"] = "ok-expected-insufficient-data"
            result["detail"] = f"health assessment 422 as expected: {health_resp.text[:160]}"
        else:
            result["status"] = "unexpected"
            result["detail"] = f"expected 422, got {health_resp.status_code}: {health_resp.text[:160]}"
        return result

    twin = post_expect_ok(base_url, f"/digital-twin/update/{vehicle_pk}/{component_pk}", {},
                          "digital twin update")
    lstm = post_expect_ok(base_url, f"/predict-lstm/{vehicle_pk}/{component_pk}", {},
                          "LSTM prediction")
    failure = post_expect_ok(base_url, f"/failure-probability/{vehicle_pk}/{component_pk}", {},
                              "failure probability")
    health = post_expect_ok(base_url, f"/health-assessment/{vehicle_pk}/{component_pk}", {},
                            "health assessment")
    result.update({
        "twin_status": twin["digital_twin"]["status"],
        "twin_score": twin["digital_twin"]["health_score"],
        "rul": lstm["predicted_rul_days"],
        "uncertainty": lstm["uncertainty_days"],
        "failure_probability": failure["failure_probability"],
        "risk_level": failure["risk_level"],
        "health_status": health["health_status"],
        "confidence": health["confidence"],
        "shap_available": health["shap"]["available"],
        "shap_feature": health["shap"]["most_influential_feature"],
        "data_gaps": health["data_gaps"],
        "conflicts": health["conflicts"],
    })
    return result


def print_summary(results):
    print()
    print("=" * 110)
    print("FLEET SUMMARY (actual computed values)")
    print("=" * 110)
    header = (f"{'Vehicle':<14}{'Profile':<12}{'N':>4}  {'Twin':<8}{'RUL':>8}  "
              f"{'P(fail)':>8} {'Risk':<8} {'Health':<9} {'Conf':<6} {'SHAP':<10}")
    print(header)
    print("-" * 110)
    dist = {}
    for r in results:
        dist[r.get("health_status", r["status"])] = dist.get(r.get("health_status", r["status"]), 0) + 1
        if r.get("health_status"):
            shap = f"{'yes:' + str(r['shap_feature']) if r['shap_available'] else 'no'}"
            print(f"{r['vehicle_id']:<14}{r['profile']:<12}{r['num_readings']:>4}  "
                  f"{str(r['twin_status']):<8}{r['rul']:>8.1f}  "
                  f"{r['failure_probability']:>8.4f} {str(r['risk_level']):<8} "
                  f"{str(r['health_status']):<9} {str(r['confidence']):<6} {shap:<10}")
        else:
            print(f"{r['vehicle_id']:<14}{r['profile']:<12}{r['num_readings']:>4}  {r['status']}: {r['detail'][:70]}")
    print("-" * 110)
    print("Health distribution:", dict(sorted(dist.items())))
    print("=" * 110)


def main():
    parser = argparse.ArgumentParser(description="SmartFleet multi-vehicle brake-pad fleet simulator")
    parser.add_argument("--config", default=CONFIG_DEFAULT)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--vehicles", type=int, default=None, help="Use only the first N config entries")
    parser.add_argument("--readings", type=int, default=None, help="Override reading count per vehicle")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-pipeline", action="store_true")
    args = parser.parse_args()

    with open(args.config) as f:
        config = json.load(f)
    specs = config["vehicles"][:args.vehicles] if args.vehicles else config["vehicles"]
    for spec in specs:
        if spec["profile"] not in PROFILES:
            raise FleetError(f"Unknown profile '{spec['profile']}' for {spec['vehicle_id']}")

    print("=" * 70)
    print(f"SmartFleet Fleet Simulator (seed={args.seed}, base={args.base_url})")
    print("=" * 70)
    for spec in specs:
        n = args.readings if args.readings is not None else spec["num_readings"]
        flag = " [INSUFFICIENT-DATA]" if spec.get("insufficient_data") else ""
        print(f"  {spec['vehicle_id']:<14} profile={spec['profile']:<11} "
              f"start={spec['start_thickness_mm']}mm/{spec['start_mileage_km']}km n={n}{flag}")
    if args.dry_run:
        print()
        print("DRY RUN: no API requests sent, database untouched.")
        print("Planned operations per vehicle: POST /vehicles, POST /components, "
              "N x POST /sensor-readings" +
              ("" if args.skip_pipeline else ", POST /digital-twin/update, POST /predict-lstm, "
               "POST /failure-probability, POST /health-assessment"))
        return 0

    results = []
    for i, spec in enumerate(specs):
        n = args.readings if args.readings is not None else spec["num_readings"]
        print()
        print(f"--- [{i + 1}/{len(specs)}] {spec['vehicle_id']} ({spec['profile']}) ---")
        rng = random.Random(args.seed + i)
        try:
            vehicle_pk = resolve_or_create_vehicle(args.base_url, spec)
            component_pk = resolve_or_create_component(args.base_url, vehicle_pk, spec)
            print(f"  IDs: human={spec['vehicle_id']}/BRK-{spec['vehicle_id']} db=({vehicle_pk},{component_pk})")
            state = VehicleState(spec, copy.deepcopy(PROFILES[spec["profile"]]), rng)
            results.append(run_pipeline_for_vehicle(
                args.base_url, vehicle_pk, component_pk, spec, state, n, args.skip_pipeline))
        except FleetError as exc:
            print(f"  FAILED: {exc}")
            results.append({"vehicle_id": spec["vehicle_id"], "profile": spec["profile"],
                            "num_readings": n, "status": "failed", "detail": str(exc)})
    print_summary(results)
    failures = [r for r in results if r["status"] not in ("ok", "ok-expected-insufficient-data")]
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
