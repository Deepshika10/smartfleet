"""16-component simulator smoke test (dry-run by default).

Verifies one simulator tick for each of the 16 demo fleet components
(4 vehicles x Brake Pad / Tire / Engine Oil / Battery).

Usage:
    venv/bin/python simulator/smoke_16_tick.py --dry-run
    venv/bin/python simulator/smoke_16_tick.py --base-url http://127.0.0.1:8000 --seed 7

Behavior:
    --dry-run (default): discovery + validation only, zero ticks.
    Without --dry-run: exactly one tick per component, sequential,
    stopping at the first failure. No retries, no rollback, no cleanup.
    Tick writes are append-only telemetry inserts performed by the API.

Exit codes: 0 = all 16 ticks verified; 1 = discovery/validation failure
or any tick/verification failure (no ticks are retried).
"""

import argparse
import copy
import json
import sys
import urllib.parse

import requests

TIMEOUT_S = 60

EXPECTED_PROFILES = {
    "LIVE-FLEET-01": "light",
    "LIVE-FLEET-02": "moderate",
    "LIVE-FLEET-03": "heavy",
    "LIVE-FLEET-04": "aggressive",
}

EXPECTED_TYPES = {"Brake Pad", "Tire", "Engine Oil", "Battery"}

# Component-specific fields that must be populated (non-null) per type.
REQUIRED_FIELDS = {
    "Brake Pad": ["temperature", "thickness", "braking_frequency", "mileage"],
    "Tire": ["tread_depth_mm", "tire_pressure_psi", "tire_temperature_c",
             "alignment_status", "mileage"],
    "Engine Oil": ["oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
                   "oil_contamination_pct", "engine_hours", "mileage"],
    "Battery": ["state_of_charge_pct", "battery_temperature_c",
                "charge_cycles", "internal_resistance_mohm", "voltage_v",
                "mileage"],
}

# Dedicated telemetry columns that must be null/absent for each type.
NULLABLE_CHECK_FIELDS = [
    "temperature", "thickness", "braking_frequency",
    "tread_depth_mm", "tire_pressure_psi", "tire_temperature_c",
    "alignment_status", "oil_temperature_c", "oil_viscosity_cst",
    "oil_pressure_bar", "oil_contamination_pct", "engine_hours",
    "state_of_charge_pct", "battery_temperature_c", "charge_cycles",
    "internal_resistance_mohm", "voltage_v",
]


class SmokeError(Exception):
    pass


def api_get(base_url, path, params=None):
    try:
        resp = requests.get(base_url + path, params=params or {},
                            timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise SmokeError(f"GET {path} connection error: {exc}")
    if resp.status_code != 200:
        raise SmokeError(
            f"GET {path} -> HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        return resp.json()
    except ValueError as exc:
        raise SmokeError(f"GET {path} returned non-JSON: {exc}")


def api_post(base_url, path, payload):
    try:
        resp = requests.post(base_url + path, json=payload, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise SmokeError(f"POST {path} connection error: {exc}")
    if resp.status_code != 200:
        raise SmokeError(
            f"POST {path} -> HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        return resp.json()
    except ValueError as exc:
        raise SmokeError(f"POST {path} returned non-JSON: {exc}")


def check_db_target(base_url, allow_remote):
    """Confirm we talk to the local dev API; never print credentials."""
    host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    print(f"API server: {urllib.parse.urlparse(base_url).netloc or base_url} "
          f"(no credentials shown or transmitted by this script)")
    if host not in ("127.0.0.1", "localhost", "::1") and not allow_remote:
        raise SmokeError(
            f"refusing to tick non-local API host {host!r}; pass "
            f"--allow-remote-host to override explicitly")
    health = api_get(base_url, "/db-test")
    if not isinstance(health, dict) or health.get("status") != "success":
        raise SmokeError(f"API /db-test unhealthy: {health!r}")
    print("API /db-test: success (database reachable)")


def discover_plan(base_url):
    """Return the ordered 16-tick plan; raise SmokeError on any mismatch."""
    config = api_get(base_url, "/simulator/config")
    if not isinstance(config, dict) or not isinstance(
            config.get("components"), list):
        raise SmokeError(
            "GET /simulator/config missing 'components[]'; refusing to guess "
            "component IDs (R1 matrix required)")
    entries = config["components"]
    vehicles = api_get(base_url, "/vehicles")
    if not isinstance(vehicles, list):
        raise SmokeError("GET /vehicles did not return a list")
    pk_by_code = {v["vehicle_id"]: v["id"] for v in vehicles
                  if isinstance(v, dict) and "vehicle_id" in v and "id" in v}

    by_vehicle = {}
    for e in entries:
        if not isinstance(e, dict):
            raise SmokeError(f"non-object components[] entry: {e!r}")
        for key in ("vehicle_id", "component_id", "component_type",
                    "profile"):
            if e.get(key) is None:
                raise SmokeError(
                    f"components[] entry missing {key!r}: {e!r}")
        by_vehicle.setdefault(e["vehicle_id"], []).append(e)

    if sorted(by_vehicle) != sorted(EXPECTED_PROFILES):
        raise SmokeError(
            f"expected vehicles {sorted(EXPECTED_PROFILES)}, got "
            f"{sorted(by_vehicle)}")

    plan = []
    for vehicle_code in sorted(by_vehicle):
        expected_profile = EXPECTED_PROFILES[vehicle_code]
        comps = by_vehicle[vehicle_code]
        if len(comps) != 4:
            raise SmokeError(
                f"{vehicle_code}: expected 4 components, found {len(comps)}")
        types = sorted(c["component_type"] for c in comps)
        if types != sorted(EXPECTED_TYPES):
            raise SmokeError(
                f"{vehicle_code}: expected one of each {sorted(EXPECTED_TYPES)}, "
                f"found {types}")
        for c in comps:
            if c["profile"] != expected_profile:
                raise SmokeError(
                    f"{vehicle_code}: component {c['component_id']} has profile "
                    f"{c['profile']!r}, expected {expected_profile!r}")
            if vehicle_code not in pk_by_code:
                raise SmokeError(
                    f"vehicle {vehicle_code} from config not found in "
                    f"GET /vehicles")
            plan.append({
                "vehicle_code": vehicle_code,
                "vehicle_id": pk_by_code[vehicle_code],
                "component_id": c["component_id"],
                "component_type": c["component_type"],
                "profile": expected_profile,
            })
    if len(plan) != 16:
        raise SmokeError(f"expected 16 tick tuples, built {len(plan)}")
    # Deterministic order: vehicle, then component type name.
    plan.sort(key=lambda t: (t["vehicle_code"], t["component_type"]))
    return plan


def read_baseline(base_url, vehicle_pk, component_id):
    rows = api_get(base_url, "/sensor-readings",
                   {"vehicle_id": vehicle_pk,
                    "component_id": component_id, "limit": 500})
    if not isinstance(rows, list):
        raise SmokeError(
            f"GET /sensor-readings did not return a list for "
            f"vehicle {vehicle_pk} component {component_id}")
    return {"count": len(rows),
            "latest_id": rows[-1].get("id") if rows else None}


def verify_reading(base_url, tick, result, baseline):
    """Verify one tick outcome; raise SmokeError with detail on mismatch."""
    if not isinstance(result, dict):
        raise SmokeError(f"tick for {tick} returned non-object")
    for key in ("reading_id", "vehicle_id", "component_id", "reading_count",
                "mileage", "timestamp"):
        if result.get(key) is None:
            raise SmokeError(
                f"tick response missing {key!r}: {result!r}")
    if result["vehicle_id"] != tick["vehicle_id"] or \
            result["component_id"] != tick["component_id"]:
        raise SmokeError(
            f"tick response routed to wrong component: {result!r}")
    if result["reading_count"] != baseline["count"] + 1:
        raise SmokeError(
            f"reading_count {result['reading_count']} != baseline "
            f"{baseline['count']} + 1")

    rows = api_get(base_url, "/sensor-readings",
                   {"vehicle_id": tick["vehicle_id"],
                    "component_id": tick["component_id"], "limit": 500})
    if len(rows) != baseline["count"] + 1:
        raise SmokeError(
            f"persisted row count {len(rows)} != baseline "
            f"{baseline['count']} + 1")
    persisted = rows[-1]
    if persisted.get("id") != result["reading_id"]:
        raise SmokeError(
            f"persisted latest id {persisted.get('id')} != tick "
            f"reading_id {result['reading_id']}")
    ctype = tick["component_type"]
    for field in REQUIRED_FIELDS[ctype]:
        if persisted.get(field) is None:
            raise SmokeError(
                f"persisted row missing required {field!r} for {ctype}: "
                f"{persisted!r}")
    for field in NULLABLE_CHECK_FIELDS:
        if field not in REQUIRED_FIELDS[ctype] and \
                persisted.get(field) is not None:
            raise SmokeError(
                f"persisted row leaks foreign field {field!r}={persisted[field]!r} "
                f"for {ctype}")
    if ctype != "Brake Pad" and "has_enough_for_lstm" in result \
            and result["has_enough_for_lstm"] is not False:
        raise SmokeError(
            f"expected has_enough_for_lstm=false for {ctype}: {result!r}")
    return persisted


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--dry-run", action="store_true", default=False)
    parser.add_argument("--allow-remote-host", action="store_true",
                        default=False,
                        help="Permit ticking a non-local API host.")
    args = parser.parse_args(argv)

    try:
        check_db_target(args.base_url, args.allow_remote_host)
        plan = discover_plan(args.base_url)
        print(f"Discovery OK: {len(plan)} components "
              f"({len({t['vehicle_code'] for t in plan})} vehicles)")
        for t in plan:
            print(f"  {t['vehicle_code']} / {t['component_type']} "
                  f"(component_id={t['component_id']}, "
                  f"profile={t['profile']})")
        if args.dry_run:
            print("Dry-run: discovery + validation only, zero ticks executed.")
            return 0

        results = []
        baselines = {}
        for t in plan:
            baselines[t["component_id"]] = read_baseline(
                args.base_url, t["vehicle_id"], t["component_id"])
        for t in plan:
            label = (f"{t['vehicle_code']} / {t['component_type']} "
                     f"(component_id={t['component_id']})")
            try:
                result = api_post(args.base_url, "/simulator/tick", {
                    "vehicle_id": t["vehicle_id"],
                    "component_id": t["component_id"],
                    "profile": t["profile"],
                    "scenario": "normal",
                    "seed": args.seed,
                })
                verify_reading(args.base_url, t, result,
                               baselines[t["component_id"]])
            except SmokeError as exc:
                print(f"FAIL {label}: {exc}")
                done = [r for r in results]
                pending = [p for p in plan
                           if p["component_id"] not in
                           {r["component_id"] for r in done}]
                print(f"Completed: {len(done)}, pending: {len(pending)}")
                for p in pending:
                    print(f"  PENDING {p['vehicle_code']} / "
                          f"{p['component_type']}")
                return 1
            results.append({
                "vehicle": t["vehicle_code"],
                "component_type": t["component_type"],
                "component_id": t["component_id"],
                "reading_id": result["reading_id"],
                "status": "verified",
            })
            print(f"PASS {label} -> reading_id={result['reading_id']}")

        print("\nSummary: 16/16 ticks verified")
        print(f"{'vehicle':<15}{'component':<12}{'component_id':<14}"
              f"{'reading_id':<12}status")
        for r in results:
            print(f"{r['vehicle']:<15}{r['component_type']:<12}"
                  f"{r['component_id']:<14}{r['reading_id']:<12}{r['status']}")
        return 0
    except SmokeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
