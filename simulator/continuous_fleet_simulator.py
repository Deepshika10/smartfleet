"""Continuous multi-vehicle brake-pad fleet simulator.

Runs until interrupted (Ctrl+C), ingesting sensor readings for an independent
4-vehicle LIVE-FLEET demo fleet and periodically running the existing
Digital Twin / LSTM / Failure Probability / Health Assessment pipeline.

Reuses physics, profiles, registration and HTTP helpers from
simulator/fleet_simulator.py (imported, not duplicated). Uses existing APIs
exclusively. Never deletes data. Prediction pipelines run strictly
sequentially per vehicle: LSTM -> Failure Probability -> Health Assessment.

Refinements implemented:
  * Prediction warm-up: a vehicle that has not yet had a successful pipeline
    retries predict-lstm on every sensor tick (the <20-reading refusal is a
    cheap pre-model check), so its first full pipeline runs as soon as the
    20-reading threshold is reached instead of waiting a full interval.
  * Tick overrun: missed ticks are skipped, never caught up; overruns logged.

Examples:
  python simulator/continuous_fleet_simulator.py --dry-run
  python simulator/continuous_fleet_simulator.py
  python simulator/continuous_fleet_simulator.py --interval 2 --prediction-interval 90 --seed 11
  python simulator/continuous_fleet_simulator.py --only LIVE-FLEET-01 --max-cycles 40 --interval 0.2
"""

import argparse
import copy
import json
import os
import random
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fleet_simulator import (
    PROFILES,
    TIMEOUT_S,
    FleetError,
    VehicleState,
    api_post,
    post_expect_ok,
    resolve_or_create_component,
    resolve_or_create_vehicle,
)

CONFIG_DEFAULT = os.path.join(os.path.dirname(__file__), "live_fleet_config.json")

PIPELINE_STEPS = ("lstm", "failure_probability", "health_assessment")


def compute_next_due(now, interval):
    """Next due time, anchored at now (no drift accumulation)."""
    return now + interval


def should_run_pipeline(now, next_pred_due, ever_succeeded):
    """Pipeline is due, or a never-succeeded vehicle retries during warm-up."""
    return ever_succeeded and now >= next_pred_due or (not ever_succeeded)


def build_summary_row(entry):
    twin = entry.get("last_twin") or {}
    pipe = entry.get("last_pipeline") or {}
    return {
        "vehicle_id": entry["spec"]["vehicle_id"],
        "thickness": entry["state"].thickness,
        "temperature": entry["state"].temperature,
        "braking": entry["state"].braking_frequency,
        "mileage": entry["state"].mileage,
        "twin_status": twin.get("status", "-"),
        "twin_score": twin.get("health_score", "-"),
        "rul": pipe.get("predicted_rul_days", "-"),
        "failure_probability": pipe.get("failure_probability", "-"),
        "health_status": pipe.get("health_status", "-"),
        "updated": entry.get("last_pipeline_time", "-"),
    }


def print_status_table(entries, cycle):
    print()
    print(f"--- fleet status @ {time.strftime('%H:%M:%S')} (cycle {cycle}) ---")
    print(f"{'Vehicle':<14}{'Thick':>7}{'Temp':>7}{'Brk':>5}{'Mileage':>10}  "
          f"{'Twin':<9}{'RUL':>7}  {'P(fail)':>8} {'Health':<9}")
    for entry in entries:
        row = build_summary_row(entry)
        twin = f"{row['twin_status']}" + (
            f" {row['twin_score']:.0f}" if isinstance(row["twin_score"], (int, float)) else "")
        rul = f"{row['rul']:.1f}" if isinstance(row["rul"], (int, float)) else "-"
        prob = f"{row['failure_probability']:.4f}" if isinstance(row["failure_probability"], (int, float)) else "-"
        print(f"{row['vehicle_id']:<14}{row['thickness']:>7.2f}{row['temperature']:>7.1f}"
              f"{row['braking']:>5}{row['mileage']:>10.0f}  "
              f"{twin:<9}{rul:>7}  {prob:>8} {str(row['health_status']):<9}")
    print(f"--- updated: {', '.join(e.get('last_pipeline_time', 'never') for e in entries)} ---")


def resume_state_from_persisted(base_url, vehicle_pk, component_pk, spec, state, timeout):
    """Initialize in-memory state from the latest persisted reading.

    Uses POST /digital-twin/update (reads the latest sensor reading for the
    pair and appends a twin state row). Never raises thickness above the
    persisted value. Returns True when resumed, False for a fresh start.
    """
    try:
        resp = api_post(base_url, f"/digital-twin/update/{vehicle_pk}/{component_pk}", {},
                        )
    except FleetError as exc:
        print(f"  Resume check failed ({exc}); starting from config values.")
        return False
    if resp.status_code != 200:
        print(f"  Resume check HTTP {resp.status_code}; starting from config values.")
        return False
    try:
        data = resp.json()
    except ValueError:
        print("  Resume check returned non-JSON; starting from config values.")
        return False
    twin = data.get("digital_twin")
    if not twin:
        print("  No persisted sensor data; starting from config values.")
        return False
    persisted_thickness = twin.get("thickness")
    persisted_mileage = twin.get("mileage")
    # Hard clamp: never initialize above the latest persisted thickness.
    state.thickness = min(float(spec["start_thickness_mm"]), float(persisted_thickness))
    state.mileage = max(float(spec.get("start_mileage_km", 0.0)), float(persisted_mileage))
    state.temperature = float(twin.get("temperature", state.temperature))
    state.braking_frequency = int(twin.get("braking_frequency", state.braking_frequency))
    print(f"  Resumed from persisted reading: thickness={state.thickness:.2f}mm, "
          f"mileage={state.mileage:.0f}km")
    return True


def run_pipeline(base_url, vehicle_pk, component_pk):
    """Strictly sequential LSTM -> Failure Probability -> Health Assessment.

    Returns (ok, result_dict, note). Warm-up refusal (<20 readings) returns
    ok=False with note='warmup' so the caller retries soon.
    """
    lstm_resp = api_post(base_url, f"/predict-lstm/{vehicle_pk}/{component_pk}", {})
    if lstm_resp.status_code == 400:
        return False, None, "warmup: fewer than 20 readings"
    if lstm_resp.status_code != 200:
        return False, None, f"lstm HTTP {lstm_resp.status_code}: {lstm_resp.text[:160]}"
    try:
        lstm = lstm_resp.json()
    except ValueError:
        return False, None, "lstm returned non-JSON"
    try:
        failure = post_expect_ok(
            base_url, f"/failure-probability/{vehicle_pk}/{component_pk}", {},
            "failure probability")
        health = post_expect_ok(
            base_url, f"/health-assessment/{vehicle_pk}/{component_pk}", {},
            "health assessment")
    except FleetError as exc:
        return False, None, str(exc)
    return True, {
        "predicted_rul_days": lstm["predicted_rul_days"],
        "uncertainty_days": lstm["uncertainty_days"],
        "failure_probability": failure["failure_probability"],
        "risk_level": failure["risk_level"],
        "health_status": health["health_status"],
        "confidence": health["confidence"],
        "shap_available": health["shap"]["available"],
        "shap_feature": health["shap"]["most_influential_feature"],
    }, "ok"


def main():
    parser = argparse.ArgumentParser(description="SmartFleet continuous 4-vehicle fleet simulator")
    parser.add_argument("--config", default=CONFIG_DEFAULT)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--interval", type=float, default=None)
    parser.add_argument("--twin-interval", type=float, default=None)
    parser.add_argument("--prediction-interval", type=float, default=None)
    parser.add_argument("--status-interval", type=float, default=None)
    parser.add_argument("--request-timeout", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--vehicles", type=int, default=None)
    parser.add_argument("--only", default=None)
    parser.add_argument("--resume", dest="resume", action="store_true", default=True)
    parser.add_argument("--no-resume", dest="resume", action="store_false")
    parser.add_argument("--no-ml", action="store_true")
    parser.add_argument("--max-cycles", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(args.config) as f:
        config = json.load(f)
    defaults = config.get("defaults", {})
    interval = args.interval if args.interval is not None else defaults.get("interval", 5)
    twin_interval = args.twin_interval if args.twin_interval is not None else defaults.get("twin_interval", 15)
    pred_interval = (args.prediction_interval if args.prediction_interval is not None
                     else defaults.get("prediction_interval", 60))
    status_interval = (args.status_interval if args.status_interval is not None
                       else defaults.get("status_interval", 15))
    timeout = (args.request_timeout if args.request_timeout is not None
               else defaults.get("request_timeout", TIMEOUT_S))
    seed = args.seed if args.seed is not None else defaults.get("seed", 42)

    import fleet_simulator as _fs
    _fs.TIMEOUT_S = timeout

    specs = list(config["vehicles"])
    if args.only:
        wanted = set(args.only.split(","))
        specs = [s for s in specs if s["vehicle_id"] in wanted]
        if not specs:
            print(f"No configured vehicles match --only {args.only}")
            return 1
    if args.vehicles:
        specs = specs[:args.vehicles]
    for spec in specs:
        if spec["profile"] not in PROFILES:
            print(f"Unknown profile '{spec['profile']}' for {spec['vehicle_id']}")
            return 1

    print("=" * 70)
    print(f"SmartFleet Continuous Fleet Simulator (seed={seed}, base={args.base_url})")
    print(f"interval={interval}s twin={twin_interval}s prediction={pred_interval}s "
          f"status={status_interval}s resume={args.resume} no_ml={args.no_ml}")
    for spec in specs:
        print(f"  {spec['vehicle_id']:<14} profile={spec['profile']:<11} "
              f"start={spec['start_thickness_mm']}mm/{spec['start_mileage_km']}km")
    if args.dry_run:
        print("DRY RUN: no API requests sent, database untouched.")
        print("Planned: register/reuse entities, POST /sensor-readings every "
              f"{interval}s per vehicle, twin every {twin_interval}s, "
              f"LSTM->FP->Assessment every {pred_interval}s per vehicle.")
        return 0

    stop = {"flag": False}

    def _handle_stop(signum, frame):
        stop["flag"] = True

    signal.signal(signal.SIGINT, _handle_stop)
    try:
        signal.signal(signal.SIGTERM, _handle_stop)
    except (ValueError, OSError):
        pass

    entries = []
    for i, spec in enumerate(specs):
        print(f"--- registering {spec['vehicle_id']} ---")
        try:
            vehicle_pk = resolve_or_create_vehicle(args.base_url, {**spec,
                "manufacture_year": spec.get("manufacture_year", 2022),
                "mileage": spec.get("start_mileage_km", 20000.0)})
            component_pk = resolve_or_create_component(args.base_url, vehicle_pk, spec)
        except FleetError as exc:
            print(f"  FAILED: {exc}")
            return 1
        state = VehicleState(spec, copy.deepcopy(PROFILES[spec["profile"]]),
                             random.Random(seed + i))
        entries.append({"spec": spec, "state": state, "vehicle_pk": vehicle_pk,
                        "component_pk": component_pk, "last_twin": None,
                        "last_pipeline": None, "last_pipeline_time": "never",
                        "pipeline_ok": False})
        if args.resume:
            resumed = resume_state_from_persisted(
                args.base_url, vehicle_pk, component_pk, spec, state, timeout)
            if not resumed:
                pass
        print(f"  IDs: human={spec['vehicle_id']}/BRK-{spec['vehicle_id']} "
              f"db=({vehicle_pk},{component_pk})")

    now = time.monotonic()
    for j, entry in enumerate(entries):
        entry["next_twin"] = now + twin_interval
        # Stagger initial pipeline attempts across vehicles.
        entry["next_pred"] = now + (j * pred_interval / len(entries))
        entry["next_status"] = now + status_interval

    cycle = 0
    total_readings = 0
    overruns = 0
    try:
        while not stop["flag"]:
            tick_start = time.monotonic()
            cycle += 1
            for entry in entries:
                spec, state = entry["spec"], entry["state"]
                reading = state.next_reading(entry["vehicle_pk"], entry["component_pk"])
                try:
                    resp = api_post(args.base_url, "/sensor-readings", reading)
                    if resp.status_code != 200:
                        print(f"  [{spec['vehicle_id']}] ingestion failed: "
                              f"{resp.status_code} {resp.text[:120]}")
                        continue
                except FleetError as exc:
                    print(f"  [{spec['vehicle_id']}] ingestion error: {exc}")
                    continue
                total_readings += 1
                now = time.monotonic()
                if not args.no_ml and now >= entry["next_twin"]:
                    try:
                        twin = post_expect_ok(
                            args.base_url,
                            f"/digital-twin/update/{entry['vehicle_pk']}/{entry['component_pk']}",
                            {}, "digital twin update")
                        entry["last_twin"] = twin["digital_twin"]
                    except FleetError as exc:
                        print(f"  [{spec['vehicle_id']}] twin update failed: {exc}")
                    entry["next_twin"] = compute_next_due(time.monotonic(), twin_interval)
                now = time.monotonic()
                if not args.no_ml and should_run_pipeline(now, entry["next_pred"],
                                                          entry["pipeline_ok"]):
                    ok, result, note = run_pipeline(
                        args.base_url, entry["vehicle_pk"], entry["component_pk"])
                    if ok:
                        entry["last_pipeline"] = result
                        entry["last_pipeline_time"] = time.strftime("%H:%M:%S")
                        entry["pipeline_ok"] = True
                        entry["next_pred"] = compute_next_due(time.monotonic(), pred_interval)
                        print(f"  [{spec['vehicle_id']}] pipeline ok: "
                              f"RUL={result['predicted_rul_days']} "
                              f"health={result['health_status']}")
                    elif note.startswith("warmup"):
                        # Cheap refusal: retry on the next tick so the first
                        # pipeline runs as soon as 20 readings exist.
                        if not entry.get("warmup_logged"):
                            print(f"  [{spec['vehicle_id']}] warming up (<20 readings); "
                                  f"pipeline will run as soon as ready.")
                            entry["warmup_logged"] = True
                    else:
                        print(f"  [{spec['vehicle_id']}] pipeline failed: {note}")
                        entry["next_pred"] = compute_next_due(time.monotonic(), pred_interval)
            now = time.monotonic()
            if now >= entries[0]["next_status"]:
                print_status_table(entries, cycle)
                for entry in entries:
                    entry["next_status"] = compute_next_due(now, status_interval)
            if args.max_cycles and cycle >= args.max_cycles:
                break
            elapsed = time.monotonic() - tick_start
            remaining = interval - elapsed
            if remaining < 0:
                overruns += 1
                print(f"  Tick overrun: processing took {elapsed:.1f}s > interval "
                      f"{interval}s; skipping catch-up (overrun #{overruns}).")
            else:
                # Sleep in small slices so Ctrl+C/SIGTERM stops promptly.
                deadline = time.monotonic() + remaining
                while not stop["flag"] and time.monotonic() < deadline:
                    time.sleep(min(0.2, deadline - time.monotonic()))
    finally:
        print()
        print("=" * 70)
        print(f"Simulator stopped after {cycle} cycles, {total_readings} readings ingested, "
              f"{overruns} tick overruns.")
        print_status_table(entries, cycle)
        print("Database left intact (append-only operation).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
