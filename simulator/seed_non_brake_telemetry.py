"""Multi-tick telemetry orchestrator for Tire, Engine Oil and Battery.

Reuses the existing simulation physics through POST /simulator/tick only.
No new physics, no threshold changes, no Digital Twin / Health Assessment
calls, no Brake Pad contact.

Discovery uses GET /simulator/config (R1 components matrix) plus
GET /vehicles. Database IDs are resolved at runtime, never hardcoded.

Usage:
    venv/bin/python simulator/seed_non_brake_telemetry.py --dry-run
    venv/bin/python simulator/seed_non_brake_telemetry.py --dry-run --ticks-tire 30 --ticks-oil 15 --max-ticks-battery 120
    venv/bin/python simulator/seed_non_brake_telemetry.py --seed 7 --batch-size 5

Behavior:
    --dry-run (default): discovery + validation + plan only, zero ticks,
        zero telemetry writes.
    Without --dry-run: sequential per-component batch loop (default 5 ticks
        per batch), stopping at the first API or validation failure.
        No retries, no rollback, no cleanup. Tick writes are append-only
        telemetry inserts performed by the API.

    Battery completion is span-based: ticking continues until the
    accumulated charge_cycles (EFC) span reaches --target-efc or
    --max-ticks-battery is reached, whichever comes first. A fixed tick
    count alone never declares Battery complete.

    On success a JSON audit manifest is written to --manifest. The manifest
    is an external audit record only; simulated readings carry no
    database-level provenance marker (sensor_reading has no source column).
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import urllib.parse
from datetime import datetime, timezone

import requests

TIMEOUT_S = 60

EXPECTED_VEHICLES = (
    "LIVE-FLEET-01",
    "LIVE-FLEET-02",
    "LIVE-FLEET-03",
    "LIVE-FLEET-04",
)

EXPECTED_NON_BRAKE_TYPES = ("Battery", "Engine Oil", "Tire")

# Dedicated telemetry that must be populated per component type.
REQUIRED_FIELDS = {
    "Tire": ["tread_depth_mm", "tire_pressure_psi", "tire_temperature_c",
             "alignment_status", "mileage"],
    "Engine Oil": ["oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
                   "oil_contamination_pct", "engine_hours", "mileage"],
    "Battery": ["state_of_charge_pct", "battery_temperature_c",
                "charge_cycles", "internal_resistance_mohm", "voltage_v",
                "mileage"],
}

# Dedicated columns that must stay NULL for each type (shared mileage excluded).
FOREIGN_FIELDS = {
    "Tire": ["temperature", "thickness", "braking_frequency",
             "oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
             "oil_contamination_pct", "engine_hours",
             "state_of_charge_pct", "battery_temperature_c", "charge_cycles",
             "internal_resistance_mohm", "voltage_v"],
    "Engine Oil": ["temperature", "thickness", "braking_frequency",
                   "tread_depth_mm", "tire_pressure_psi", "tire_temperature_c",
                   "alignment_status",
                   "state_of_charge_pct", "battery_temperature_c",
                   "charge_cycles", "internal_resistance_mohm", "voltage_v"],
    "Battery": ["temperature", "thickness", "braking_frequency",
                "tread_depth_mm", "tire_pressure_psi", "tire_temperature_c",
                "alignment_status",
                "oil_temperature_c", "oil_viscosity_cst", "oil_pressure_bar",
                "oil_contamination_pct", "engine_hours"],
}

# Counter used for the minimum-span gate per type.
SPAN_FIELD = {
    "Tire": "mileage",
    "Engine Oil": "engine_hours",
    "Battery": "charge_cycles",
}

MIN_SPAN = {
    "Tire": 50.0,
    "Engine Oil": 5.0,
    "Battery": 0.5,
}

MIN_READINGS = {
    "Tire": 10,
    "Engine Oil": 10,
    "Battery": 10,
}

# Midpoint per-tick step estimates per profile, for dry-run expected spans.
# Derived from the existing profile uniform ranges (offline, seed-independent).
PROFILE_STEP_MID = {
    "Tire": {"light": 2.0, "moderate": 3.0, "heavy": 5.5, "aggressive": 7.0},
    "Engine Oil": {"light": 1.0, "moderate": 1.75, "heavy": 3.0, "aggressive": 4.5},
    "Battery": {"light": 0.005, "moderate": 0.0095, "heavy": 0.017,
                "aggressive": 0.027},
}

DEFAULT_TICKS = {"Tire": 30, "Engine Oil": 15, "Battery": 60}
DEFAULT_MAX_TICKS_BATTERY = 150
DEFAULT_TARGET_EFC = 0.5


class SeedError(Exception):
    """Fatal orchestration error; caller stops immediately."""


# ---------------------------------------------------------------------------
# Pure helpers (offline-testable, no HTTP).
# ---------------------------------------------------------------------------

def split_batches(total: int, batch_size: int) -> list[int]:
    """Split a tick total into batch sizes of at most batch_size."""
    if total < 0:
        raise SeedError(f"tick total must be non-negative, got {total}")
    if batch_size < 1 or batch_size > 10:
        raise SeedError(f"batch_size must be within 1..10, got {batch_size}")
    batches: list[int] = []
    remaining = total
    while remaining > 0:
        take = min(batch_size, remaining)
        batches.append(take)
        remaining -= take
    return batches


def expected_span(component_type: str, profile: str, ticks: int) -> float:
    """Midpoint span estimate for dry-run display (not a guarantee)."""
    try:
        step = PROFILE_STEP_MID[component_type][profile]
    except KeyError:
        raise SeedError(f"unknown type/profile for span estimate: "
                        f"{component_type}/{profile}")
    return round(step * ticks, 3)


def build_plan(config_components: list,
               vehicles: list,
               ticks: dict) -> list[dict]:
    """Validate discovery payloads and build the 12-component tick plan.

    Raises SeedError on any mismatch. Never touches Brake Pad entries.
    """
    if not isinstance(config_components, list):
        raise SeedError("GET /simulator/config 'components' is not a list")
    if not isinstance(vehicles, list):
        raise SeedError("GET /vehicles did not return a list")
    pk_by_code = {v["vehicle_id"]: v["id"] for v in vehicles
                  if isinstance(v, dict) and "vehicle_id" in v and "id" in v}

    by_vehicle: dict[str, list[dict]] = {}
    for entry in config_components:
        if not isinstance(entry, dict):
            raise SeedError(f"non-object components[] entry: {entry!r}")
        for key in ("vehicle_id", "component_id", "component_type", "profile"):
            if entry.get(key) is None:
                raise SeedError(f"components[] entry missing {key!r}: {entry!r}")
        if entry["component_type"] == "Brake Pad":
            continue
        by_vehicle.setdefault(entry["vehicle_id"], []).append(entry)

    if sorted(by_vehicle) != sorted(EXPECTED_VEHICLES):
        raise SeedError(f"expected non-brake components on vehicles "
                        f"{sorted(EXPECTED_VEHICLES)}, got {sorted(by_vehicle)}")

    plan: list[dict] = []
    for vehicle_code in sorted(by_vehicle):
        comps = by_vehicle[vehicle_code]
        types = sorted(c["component_type"] for c in comps)
        if types != sorted(EXPECTED_NON_BRAKE_TYPES):
            raise SeedError(f"{vehicle_code}: expected one of each "
                            f"{sorted(EXPECTED_NON_BRAKE_TYPES)}, found {types}")
        profiles = {c["profile"] for c in comps}
        if len(profiles) != 1:
            raise SeedError(f"{vehicle_code}: mixed profiles {sorted(profiles)}; "
                            f"refusing to guess")
        profile = next(iter(profiles))
        if vehicle_code not in pk_by_code:
            raise SeedError(f"vehicle {vehicle_code} not found in GET /vehicles")
        for comp in comps:
            ctype = comp["component_type"]
            planned = int(ticks[ctype])
            plan.append({
                "vehicle_code": vehicle_code,
                "vehicle_id": pk_by_code[vehicle_code],
                "component_id": comp["component_id"],
                "component_type": ctype,
                "profile": profile,
                "planned_ticks": planned,
                "expected_span": expected_span(ctype, profile, planned),
                "span_unit": {"Tire": "km", "Engine Oil": "engine_hours",
                              "Battery": "EFC"}[ctype],
            })
    if len(plan) != 12:
        raise SeedError(f"expected 12 non-brake components, built {len(plan)}")
    plan.sort(key=lambda t: (t["vehicle_code"], t["component_type"]))
    return plan


def finite_numbers(values: list) -> bool:
    import math
    return all(isinstance(v, (int, float)) and not isinstance(v, bool)
               and math.isfinite(float(v)) for v in values)


def compute_span(rows: list[dict], field: str) -> float | None:
    """Span of a counter field over persisted rows, or None if unavailable."""
    vals = [r.get(field) for r in rows
            if isinstance(r, dict) and r.get(field) is not None]
    if len(vals) < 2:
        return 0.0 if len(vals) == 1 else None
    if not finite_numbers(vals):
        return None
    return float(max(vals) - min(vals))


def trailing_span(rows: list[dict], field: str, window: int = 50) -> float | None:
    """Span over the trailing window, mirroring the models' trend window.

    Prediction/health models fit trends on at most the most recent 50
    readings (trend_max_readings=50) and gate sufficiency on that window's
    span, so completion must be judged on the trailing window, not full
    history. Full-history span is still recorded for the audit manifest.
    """
    if window < 1:
        raise SeedError(f"window must be positive, got {window}")
    return compute_span(rows[-window:], field)


def verify_rows(rows: list[dict],
                component_type: str,
                expected_count: int) -> dict:
    """Validate a batch of persisted rows. Raises SeedError on mismatch."""
    if not isinstance(rows, list):
        raise SeedError(f"GET /sensor-readings did not return a list for "
                        f"{component_type}")
    if len(rows) != expected_count:
        raise SeedError(f"{component_type}: persisted count {len(rows)} != "
                        f"expected {expected_count}")
    for row in rows:
        for field in REQUIRED_FIELDS[component_type]:
            if row.get(field) is None:
                raise SeedError(f"{component_type}: row {row.get('id')} missing "
                                f"required {field!r}")
        for field in FOREIGN_FIELDS[component_type]:
            if row.get(field) is not None:
                raise SeedError(f"{component_type}: row {row.get('id')} leaks "
                                f"foreign {field!r}={row[field]!r}")
    # Monotonic counters (allow 1e-9 tolerance).
    for field in (["mileage"] + ([SPAN_FIELD[component_type]]
                                 if SPAN_FIELD[component_type] != "mileage"
                                 else [])):
        vals = [r[field] for r in rows]
        for prev, cur in zip(vals, vals[1:]):
            if float(cur) < float(prev) - 1e-9:
                raise SeedError(f"{component_type}: decreasing {field}: "
                                f"{prev} -> {cur}")
    span = compute_span(rows, SPAN_FIELD[component_type])
    return {"count": len(rows), "span": span,
            "span_field": SPAN_FIELD[component_type],
            "span_met": span is not None and span >= MIN_SPAN[component_type]}


def debut_counters(rows: list[dict]) -> dict:
    """First-row counters for the audit manifest."""
    if not rows:
        return {}
    first = rows[0]
    return {k: first.get(k) for k in
            ("mileage", "engine_hours", "charge_cycles",
             "tread_depth_mm", "oil_viscosity_cst", "oil_contamination_pct",
             "internal_resistance_mohm", "state_of_charge_pct")}


def final_counters(rows: list[dict]) -> dict:
    """Last-row counters for the audit manifest."""
    if not rows:
        return {}
    last = rows[-1]
    return {k: last.get(k) for k in
            ("mileage", "engine_hours", "charge_cycles",
             "tread_depth_mm", "oil_viscosity_cst", "oil_contamination_pct",
             "internal_resistance_mohm", "state_of_charge_pct")}


def build_manifest(plan: list[dict],
                   results: dict,
                   started_at: str,
                   finished_at: str,
                   seed: int,
                   scenario: str) -> dict:
    """Assemble the external audit manifest (no provenance claims)."""
    entries = []
    for item in plan:
        cid = item["component_id"]
        res = results.get(cid, {})
        entries.append({
            "vehicle_code": item["vehicle_code"],
            "vehicle_id": item["vehicle_id"],
            "component_id": cid,
            "component_type": item["component_type"],
            "profile": item["profile"],
            "scenario": scenario,
            "seed": seed,
            "planned_ticks": item["planned_ticks"],
            "executed_ticks": res.get("executed_ticks", 0),
            "reading_ids": res.get("reading_ids", []),
            "baseline_count": res.get("baseline_count"),
            "final_count": res.get("final_count"),
            "initial_counters": res.get("initial_counters", {}),
            "final_counters": res.get("final_counters", {}),
            "span_field": SPAN_FIELD[item["component_type"]],
            "span_value": res.get("span_value"),
            "span_required": MIN_SPAN[item["component_type"]],
            "span_met": res.get("span_met", False),
            "min_readings_required": MIN_READINGS[item["component_type"]],
            "readings_met": (res.get("final_count") or 0) >= MIN_READINGS[item["component_type"]],
            "battery_target_efc": DEFAULT_TARGET_EFC
            if item["component_type"] == "Battery" else None,
        })
    return {
        "tool": "simulator/seed_non_brake_telemetry.py",
        "started_at": started_at,
        "finished_at": finished_at,
        "seed": seed,
        "scenario": scenario,
        "note": "External audit record only. Simulated readings carry no "
                "database-level provenance marker; sensor_reading has no "
                "source column.",
        "components": entries,
    }


# ---------------------------------------------------------------------------
# HTTP layer (live only; never used by --dry-run or offline tests).
# ---------------------------------------------------------------------------

def api_get(base_url: str, path: str, params: dict | None = None):
    try:
        resp = requests.get(base_url + path, params=params or {},
                            timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise SeedError(f"GET {path} connection error: {exc}")
    if resp.status_code != 200:
        raise SeedError(f"GET {path} -> HTTP {resp.status_code}: "
                        f"{resp.text[:300]}")
    try:
        return resp.json()
    except ValueError as exc:
        raise SeedError(f"GET {path} returned non-JSON: {exc}")


def api_post(base_url: str, path: str, payload: dict):
    try:
        resp = requests.post(base_url + path, json=payload, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        raise SeedError(f"POST {path} connection error: {exc}")
    if resp.status_code != 200:
        raise SeedError(f"POST {path} -> HTTP {resp.status_code}: "
                        f"{resp.text[:300]}")
    try:
        return resp.json()
    except ValueError as exc:
        raise SeedError(f"POST {path} returned non-JSON: {exc}")


def check_db_target(base_url: str, allow_remote: bool) -> None:
    host = (urllib.parse.urlparse(base_url).hostname or "").lower()
    print(f"API server: {urllib.parse.urlparse(base_url).netloc or base_url} "
          f"(no credentials shown or transmitted by this script)")
    if host not in ("127.0.0.1", "localhost", "::1") and not allow_remote:
        raise SeedError(f"refusing to tick non-local API host {host!r}; pass "
                        f"--allow-remote-host to override explicitly")
    health = api_get(base_url, "/db-test")
    if not isinstance(health, dict) or health.get("status") != "success":
        raise SeedError(f"API /db-test unhealthy: {health!r}")
    print("API /db-test: success (database reachable)")


def read_rows(base_url: str, vehicle_id: int, component_id: int,
              limit: int = 500) -> list[dict]:
    rows = api_get(base_url, "/sensor-readings",
                   {"vehicle_id": vehicle_id, "component_id": component_id,
                    "limit": limit})
    if not isinstance(rows, list):
        raise SeedError(f"GET /sensor-readings did not return a list for "
                        f"vehicle {vehicle_id} component {component_id}")
    return rows


def run_component(base_url: str, item: dict, batch_size: int, seed: int,
                  scenario: str, max_ticks: int, target_efc: float) -> dict:
    """Tick one component in small batches with per-batch validation."""
    ctype = item["component_type"]
    vehicle_id = item["vehicle_id"]
    component_id = item["component_id"]
    baseline_rows = read_rows(base_url, vehicle_id, component_id)
    baseline_count = len(baseline_rows)
    planned = item["planned_ticks"]
    # Battery: planned ticks are an initial budget; completion is span-based
    # up to max_ticks.
    budget = max_ticks if ctype == "Battery" else planned
    batches = split_batches(budget, batch_size) if budget else []
    reading_ids: list[int] = []
    executed = 0
    for batch in batches:
        for _ in range(batch):
            if ctype == "Battery":
                rows_now = read_rows(base_url, vehicle_id, component_id)
                span_now = trailing_span(rows_now, "charge_cycles")
                if span_now is not None and span_now >= target_efc:
                    break
            result = api_post(base_url, "/simulator/tick", {
                "vehicle_id": vehicle_id,
                "component_id": component_id,
                "profile": item["profile"],
                "scenario": scenario,
                "seed": seed,
            })
            for key in ("reading_id", "vehicle_id", "component_id",
                        "reading_count", "mileage", "timestamp"):
                if result.get(key) is None:
                    raise SeedError(f"tick response missing {key!r}: {result!r}")
            if (result["vehicle_id"] != vehicle_id
                    or result["component_id"] != component_id):
                raise SeedError(f"tick routed to wrong component: {result!r}")
            if result["reading_count"] != baseline_count + executed + 1:
                raise SeedError(f"reading_count {result['reading_count']} != "
                                f"expected {baseline_count + executed + 1}")
            reading_ids.append(result["reading_id"])
            executed += 1
        rows = read_rows(base_url, vehicle_id, component_id)
        check = verify_rows(rows, ctype, baseline_count + executed)
        if ctype == "Battery":
            span = trailing_span(rows, "charge_cycles")
            if span is not None and span >= target_efc:
                break
    rows = read_rows(base_url, vehicle_id, component_id)
    check = verify_rows(rows, ctype, baseline_count + executed)
    # Battery stop condition uses the trailing model window, not full history.
    window_span = trailing_span(rows, "charge_cycles") if ctype == "Battery" else None
    return {
        "executed_ticks": executed,
        "reading_ids": reading_ids,
        "baseline_count": baseline_count,
        "final_count": len(rows),
        "initial_counters": debut_counters(baseline_rows),
        "final_counters": final_counters(rows),
        "span_value": check["span"],
        "span_met": check["span_met"],
        "window_span_value": window_span,
        "window_span_met": (window_span is not None and window_span >= MIN_SPAN["Battery"])
        if ctype == "Battery" else check["span_met"],
    }


def print_plan(plan: list[dict]) -> None:
    print(f"Plan: {len(plan)} non-brake components (Brake Pad excluded)")
    print(f"{'vehicle':<15}{'type':<12}{'comp_id':<9}{'profile':<12}"
          f"{'ticks':>6}  {'expected_span':>14}")
    for item in plan:
        print(f"{item['vehicle_code']:<15}{item['component_type']:<12}"
              f"{item['component_id']:<9}{item['profile']:<12}"
              f"{item['planned_ticks']:>6}  "
              f"{item['expected_span']:>8} {item['span_unit']}")
    print("Expected spans are midpoint estimates from existing profile ranges;")
    print("Battery completion is determined by actual EFC span, not tick count.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--dry-run", action="store_true", default=False)
    parser.add_argument("--ticks-tire", type=int, default=DEFAULT_TICKS["Tire"])
    parser.add_argument("--ticks-oil", type=int, default=DEFAULT_TICKS["Engine Oil"])
    parser.add_argument("--ticks-battery", type=int,
                        default=DEFAULT_TICKS["Battery"])
    parser.add_argument("--max-ticks-battery", type=int,
                        default=DEFAULT_MAX_TICKS_BATTERY)
    parser.add_argument("--target-efc", type=float, default=DEFAULT_TARGET_EFC)
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--scenario", default="normal",
                        choices=("normal", "accelerated"))
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--allow-remote-host", action="store_true",
                        default=False)
    args = parser.parse_args(argv)

    ticks = {"Tire": args.ticks_tire, "Engine Oil": args.ticks_oil,
             "Battery": args.ticks_battery}
    for ctype, total in ticks.items():
        if total < 0:
            print(f"ERROR: --ticks for {ctype} must be non-negative",
                  file=sys.stderr)
            return 1
    if not (1 <= args.batch_size <= 10):
        print("ERROR: --batch-size must be within 1..10", file=sys.stderr)
        return 1

    try:
        check_db_target(args.base_url, args.allow_remote_host)
        config = api_get(args.base_url, "/simulator/config")
        components = config.get("components") if isinstance(config, dict) else None
        vehicles = api_get(args.base_url, "/vehicles")
        plan = build_plan(copy.deepcopy(components), vehicles, ticks)
        print(f"Discovery OK: {len(plan)} non-brake components "
              f"({len({p['vehicle_code'] for p in plan})} vehicles)")
        print_plan(plan)
        if args.dry_run:
            print("Dry-run: discovery + validation only, zero ticks executed, "
                  "database untouched.")
            return 0

        started_at = datetime.now(timezone.utc).isoformat()
        results: dict[int, dict] = {}
        pending = list(plan)
        try:
            for item in plan:
                label = (f"{item['vehicle_code']} / {item['component_type']} "
                         f"(component_id={item['component_id']})")
                print(f"--- {label} profile={item['profile']} "
                      f"planned={item['planned_ticks']} ---")
                res = run_component(args.base_url, item, args.batch_size,
                                    args.seed, args.scenario,
                                    args.max_ticks_battery, args.target_efc)
                results[item["component_id"]] = res
                pending = [p for p in plan if p["component_id"] not in results]
                print(f"  ticks={res['executed_ticks']} "
                      f"count={res['baseline_count']}->{res['final_count']} "
                      f"span={res['span_value']} "
                      f"(required {MIN_SPAN[item['component_type']]}) "
                      f"span_met={res['span_met']}")
                if (item["component_type"] == "Battery"
                        and not res["span_met"]):
                    print(f"  WARNING: Battery EFC target {args.target_efc} "
                          f"not reached within max ticks "
                          f"{args.max_ticks_battery}; stopping anyway.")
                    break
        except SeedError as exc:
            done = sorted(results)
            print(f"FAIL: {exc}", file=sys.stderr)
            print(f"Completed: {len(done)}, pending: {len(pending)}")
            for p in pending:
                print(f"  PENDING {p['vehicle_code']} / {p['component_type']} "
                      f"(component_id={p['component_id']})")
            return 1
        finished_at = datetime.now(timezone.utc).isoformat()
        manifest = build_manifest(plan, results, started_at, finished_at,
                                 args.seed, args.scenario)
        path = args.manifest or (
            f"simulator/seed_manifest_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2, default=str)
        print(f"Manifest written to {path}")
        print(f"Summary: {len(results)}/{len(plan)} components seeded")
        return 0
    except SeedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
