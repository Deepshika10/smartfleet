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

# ---------------------------------------------------------------------------
# Tire simulation (synthetic assumptions — NOT validated real-world data).
# Tread depth only decreases (floored at TIRE_MIN_TREAD_MM). Pressure is a
# bounded per-tick perturbation around nominal (a simplification; a full
# random-walk with persisted history arrives with tire DB columns in Stage 2).
# Alignment is a deterministic function of (seed, tick_index) so it stays
# sticky across restarts without requiring new database columns.
# ---------------------------------------------------------------------------

TIRE_MIN_TREAD_MM = 1.0
TIRE_PRESSURE_NOMINAL_PSI = 32.0
TIRE_PRESSURE_MIN_PSI = 20.0
TIRE_PRESSURE_MAX_PSI = 50.0

ALIGNMENT_STATES = ("OK", "SUSPECT", "MISALIGNED")

TIRE_PROFILES = {
    "light": {
        "wear_lo": 0.002, "wear_hi": 0.006,
        "mileage_lo": 1.0, "mileage_hi": 3.0,
        "temp_offset": 0.0,
    },
    "moderate": {
        "wear_lo": 0.005, "wear_hi": 0.012,
        "mileage_lo": 1.0, "mileage_hi": 5.0,
        "temp_offset": 0.0,
    },
    "heavy": {
        "wear_lo": 0.010, "wear_hi": 0.022,
        "mileage_lo": 3.0, "mileage_hi": 8.0,
        "temp_offset": 5.0,
    },
    "aggressive": {
        "wear_lo": 0.020, "wear_hi": 0.040,
        "mileage_lo": 4.0, "mileage_hi": 10.0,
        "temp_offset": 10.0,
    },
}


def tire_alignment_at(seed, tick_index):
    """Deterministic alignment state for a 1-based tick index.

    Synthetic assumption: onset thresholds drawn once from the seed; the state
    is sticky (OK -> SUSPECT -> MISALIGNED) and reproducible across restarts
    without any persisted column.
    """
    import random as _random

    seed = 0 if seed is None else int(seed)
    n = max(1, int(tick_index))
    rng = _random.Random(seed ^ 0xA17)
    onset_suspect = 25 + int(rng.uniform(0, 30))
    onset_misaligned = onset_suspect + 15 + int(rng.uniform(0, 30))
    if n >= onset_misaligned:
        return "MISALIGNED"
    if n >= onset_suspect:
        return "SUSPECT"
    return "OK"


class TireState:
    """Independent per-vehicle tire state (never shared).

    Synthetic simulation assumptions — not validated real-world engineering.
    """

    def __init__(self, spec, profile, rng, seed=42):
        self.spec = spec
        self.profile = profile
        self.rng = rng
        self.seed = 42 if seed is None else int(seed)
        self.tick_index = 0
        self.tread_depth_mm = float(spec.get("start_tread_mm", 8.0))
        self.tire_pressure_psi = float(spec.get("start_pressure_psi", TIRE_PRESSURE_NOMINAL_PSI))
        self.tire_temperature_c = 30.0
        self.mileage = float(spec.get("start_mileage_km", 0.0))
        self.alignment_status = "OK"

    def next_reading(self, vehicle_pk, component_pk):
        p = self.profile
        self.tick_index += 1

        mileage_step = self.rng.uniform(p["mileage_lo"], p["mileage_hi"])
        self.mileage += mileage_step

        temperature = (
            25.0
            + float(p.get("temp_offset", 0.0))
            + min(8.0, mileage_step * 1.5)
            + self.rng.uniform(-3.0, 3.0)
        )
        self.tire_temperature_c = temperature

        pressure = (
            TIRE_PRESSURE_NOMINAL_PSI
            + self.rng.uniform(-1.5, 1.5)
            + (temperature - 30.0) * 0.03
        )
        self.tire_pressure_psi = max(
            TIRE_PRESSURE_MIN_PSI, min(TIRE_PRESSURE_MAX_PSI, pressure)
        )

        self.alignment_status = tire_alignment_at(self.seed, self.tick_index)

        underinflation = max(0.0, (30.0 - self.tire_pressure_psi) / 10.0)
        misalignment = {"OK": 0.0, "SUSPECT": 0.25, "MISALIGNED": 0.6}[self.alignment_status]
        temp_factor = max(0.0, (temperature - 25.0) / 100.0)
        wear = self.rng.uniform(p["wear_lo"], p["wear_hi"])
        wear *= 1.0 + 0.5 * underinflation + misalignment + temp_factor
        self.tread_depth_mm = max(
            TIRE_MIN_TREAD_MM, self.tread_depth_mm - wear
        )

        return {
            "vehicle_id": vehicle_pk,
            "component_id": component_pk,
            "tread_depth_mm": round(self.tread_depth_mm, 3),
            "tire_pressure_psi": round(self.tire_pressure_psi, 2),
            "tire_temperature_c": round(self.tire_temperature_c, 2),
            "mileage": round(self.mileage, 2),
            "alignment_status": self.alignment_status,
        }


class FleetError(Exception):
    pass


# ---------------------------------------------------------------------------
# Engine Oil simulation (synthetic assumptions — NOT validated real-world data).
# Models oil degradation as a function of operating hours, mileage, load, and
# temperature: contamination rises monotonically (capped at 100%), viscosity
# falls with shear/contamination (floored), and pressure responds to
# temperature and degradation. These are plausible synthetic dynamics for
# building a telemetry foundation, NOT experimentally validated oil
# degradation equations.
# ---------------------------------------------------------------------------

OIL_TEMP_NOMINAL_C = 95.0
OIL_VISCOSITY_NOMINAL_CST = 11.5
OIL_VISCOSITY_MIN_CST = 4.0
OIL_VISCOSITY_MAX_CST = 30.0
OIL_PRESSURE_NOMINAL_BAR = 4.0
OIL_CONTAMINATION_START_PCT = 0.0

OIL_PROFILES = {
    "light": {
        "hours_lo": 0.5, "hours_hi": 1.5,
        "mileage_lo": 1.0, "mileage_hi": 3.0,
        "temp_offset": 0.0,
        "contam_lo": 0.02, "contam_hi": 0.06,
        "shear_lo": 0.002, "shear_hi": 0.006,
        "load": 0.4,
    },
    "moderate": {
        "hours_lo": 1.0, "hours_hi": 2.5,
        "mileage_lo": 1.0, "mileage_hi": 5.0,
        "temp_offset": 5.0,
        "contam_lo": 0.04, "contam_hi": 0.10,
        "shear_lo": 0.004, "shear_hi": 0.010,
        "load": 0.6,
    },
    "heavy": {
        "hours_lo": 2.0, "hours_hi": 4.0,
        "mileage_lo": 3.0, "mileage_hi": 8.0,
        "temp_offset": 10.0,
        "contam_lo": 0.08, "contam_hi": 0.18,
        "shear_lo": 0.008, "shear_hi": 0.018,
        "load": 0.8,
    },
    "aggressive": {
        "hours_lo": 3.0, "hours_hi": 6.0,
        "mileage_lo": 4.0, "mileage_hi": 10.0,
        "temp_offset": 15.0,
        "contam_lo": 0.15, "contam_hi": 0.30,
        "shear_lo": 0.015, "shear_hi": 0.030,
        "load": 1.0,
    },
}


class EngineOilState:
    """Independent per-vehicle engine oil state (never shared).

    Synthetic simulation assumptions — not validated real-world engineering.
    """

    def __init__(self, spec, profile, rng, seed=42):
        self.spec = spec
        self.profile = profile
        self.rng = rng
        self.seed = 42 if seed is None else int(seed)
        self.tick_index = 0
        self.oil_viscosity_cst = float(
            spec.get("start_viscosity_cst", OIL_VISCOSITY_NOMINAL_CST)
        )
        self.oil_contamination_pct = float(
            spec.get("start_contamination_pct", OIL_CONTAMINATION_START_PCT)
        )
        self.oil_pressure_bar = float(
            spec.get("start_pressure_bar", OIL_PRESSURE_NOMINAL_BAR)
        )
        self.oil_temperature_c = float(OIL_TEMP_NOMINAL_C)
        self.engine_hours = float(spec.get("start_engine_hours", 0.0))
        self.mileage = float(spec.get("start_mileage_km", 0.0))

    def next_reading(self, vehicle_pk, component_pk):
        p = self.profile
        self.tick_index += 1

        hours_step = self.rng.uniform(p["hours_lo"], p["hours_hi"])
        self.engine_hours += hours_step

        mileage_step = self.rng.uniform(p["mileage_lo"], p["mileage_hi"])
        self.mileage += mileage_step

        load = float(p.get("load", 0.6))
        temperature = (
            OIL_TEMP_NOMINAL_C
            + float(p.get("temp_offset", 0.0))
            + load * 8.0
            + self.rng.uniform(-3.0, 3.0)
        )
        # Clamp to schema limits so simulated readings always validate.
        temperature = max(-30.0, min(160.0, temperature))
        self.oil_temperature_c = temperature

        temp_factor = max(0.0, (temperature - OIL_TEMP_NOMINAL_C) / 40.0)
        contam_step = self.rng.uniform(p["contam_lo"], p["contam_hi"])
        contam_step *= 1.0 + temp_factor + 0.5 * load
        self.oil_contamination_pct = min(
            100.0, self.oil_contamination_pct + contam_step
        )

        shear = self.rng.uniform(p["shear_lo"], p["shear_hi"])
        shear *= 1.0 + (self.oil_contamination_pct / 100.0)
        self.oil_viscosity_cst = max(
            OIL_VISCOSITY_MIN_CST, self.oil_viscosity_cst - shear
        )

        pressure = (
            OIL_PRESSURE_NOMINAL_BAR
            - 0.01 * self.oil_contamination_pct
            - 0.01 * max(0.0, temperature - OIL_TEMP_NOMINAL_C)
            + self.rng.uniform(-0.15, 0.15)
        )
        self.oil_pressure_bar = max(0.0, min(8.0, pressure))

        return {
            "vehicle_id": vehicle_pk,
            "component_id": component_pk,
            "oil_temperature_c": round(self.oil_temperature_c, 2),
            "oil_viscosity_cst": round(self.oil_viscosity_cst, 3),
            "oil_pressure_bar": round(self.oil_pressure_bar, 2),
            "oil_contamination_pct": round(self.oil_contamination_pct, 3),
            "engine_hours": round(self.engine_hours, 2),
            "mileage": round(self.mileage, 2),
        }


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


# ---------------------------------------------------------------------------
# Battery simulation (synthetic assumptions — NOT validated electrochemistry).
# Models SoC discharge with deterministic scheduled charging, cumulative
# Equivalent Full Cycles (EFC) from discharged capacity only, gradual
# resistance growth, and a synthetic linear pack-level voltage relationship.
# These are plausible synthetic dynamics for building a telemetry foundation,
# NOT experimentally validated battery equations.
# ---------------------------------------------------------------------------

BATTERY_SOC_START_PCT = 85.0
BATTERY_SOC_CHARGE_THRESHOLD_PCT = 25.0
BATTERY_SOC_CHARGE_TARGET_PCT = 92.0
BATTERY_SOC_CHARGE_NOISE = 2.0
BATTERY_TEMP_AMBIENT_C = 25.0
BATTERY_RESISTANCE_START_MOHM = 45.0
BATTERY_VOLTAGE_BASE_V = 300.0

BATTERY_PROFILES = {
    "light": {
        "discharge_lo": 0.3, "discharge_hi": 0.8,
        "mileage_lo": 1.0, "mileage_hi": 3.0,
        "temp_offset": 0.0,
        "age_lo": 0.002, "age_hi": 0.006,
        "load": 0.4,
    },
    "moderate": {
        "discharge_lo": 0.6, "discharge_hi": 1.5,
        "mileage_lo": 1.0, "mileage_hi": 5.0,
        "temp_offset": 5.0,
        "age_lo": 0.004, "age_hi": 0.010,
        "load": 0.6,
    },
    "heavy": {
        "discharge_lo": 1.2, "discharge_hi": 2.5,
        "mileage_lo": 3.0, "mileage_hi": 8.0,
        "temp_offset": 10.0,
        "age_lo": 0.008, "age_hi": 0.018,
        "load": 0.8,
    },
    "aggressive": {
        "discharge_lo": 2.0, "discharge_hi": 4.0,
        "mileage_lo": 4.0, "mileage_hi": 10.0,
        "temp_offset": 15.0,
        "age_lo": 0.015, "age_hi": 0.030,
        "load": 1.0,
    },
}


class BatteryState:
    """Independent per-vehicle battery state (never shared).

    Synthetic simulation assumptions — not validated electrochemical data.
    EFC order is mandatory: record SoC, discharge, clamp, accrue EFC from
    discharged capacity, then evaluate charging. Charging never touches EFC.
    """

    def __init__(self, spec, profile, rng, seed=42):
        self.spec = spec
        self.profile = profile
        self.rng = rng
        self.seed = 42 if seed is None else int(seed)
        self.tick_index = 0
        self.init_resistance_mohm = float(
            spec.get("start_resistance_mohm", BATTERY_RESISTANCE_START_MOHM)
        )
        self.state_of_charge_pct = float(
            spec.get("start_soc_pct", BATTERY_SOC_START_PCT)
        )
        self.battery_temperature_c = float(BATTERY_TEMP_AMBIENT_C)
        self.charge_cycles = 0.0
        self.internal_resistance_mohm = float(self.init_resistance_mohm)
        self.voltage_v = float(BATTERY_VOLTAGE_BASE_V)
        self.mileage = float(spec.get("start_mileage_km", 0.0))

    def next_reading(self, vehicle_pk, component_pk):
        p = self.profile
        self.tick_index += 1

        mileage_step = self.rng.uniform(p["mileage_lo"], p["mileage_hi"])
        self.mileage += mileage_step

        # 1-4. Record SoC, discharge, clamp, accrue EFC before charging.
        soc_before = float(self.state_of_charge_pct)
        discharge = self.rng.uniform(p["discharge_lo"], p["discharge_hi"])
        soc_after_discharge = max(0.0, min(100.0, soc_before - discharge))
        discharged_pct = max(0.0, soc_before - soc_after_discharge)
        self.charge_cycles += discharged_pct / 100.0
        soc = soc_after_discharge

        # 5-7. Deterministic scheduled charging, then final clamp.
        charging = soc < BATTERY_SOC_CHARGE_THRESHOLD_PCT
        if charging:
            soc = min(
                100.0,
                BATTERY_SOC_CHARGE_TARGET_PCT
                + self.rng.uniform(-BATTERY_SOC_CHARGE_NOISE,
                                    BATTERY_SOC_CHARGE_NOISE),
            )
        self.state_of_charge_pct = max(0.0, min(100.0, soc))

        load = float(p.get("load", 0.6))
        temperature = (
            BATTERY_TEMP_AMBIENT_C
            + float(p.get("temp_offset", 0.0))
            + load * 6.0
            + (8.0 if charging else 0.0)
            + self.rng.uniform(-2.0, 2.0)
        )
        # Clamp to schema limits so simulated readings always validate.
        temperature = max(-20.0, min(100.0, temperature))
        self.battery_temperature_c = temperature

        # Bounded non-negative temperature factor for aging.
        temp_factor = max(0.0, temperature - 25.0) / 100.0
        aging = self.rng.uniform(p["age_lo"], p["age_hi"])
        aging *= 1.0 + (self.charge_cycles / 500.0) + temp_factor
        self.internal_resistance_mohm = max(
            float(self.init_resistance_mohm),
            self.internal_resistance_mohm + aging,
        )

        # Synthetic pack-level voltage from the final SoC and current
        # temperature/resistance — not an individual cell measurement.
        resistance_excess = (self.internal_resistance_mohm
                             - float(self.init_resistance_mohm))
        voltage = (
            BATTERY_VOLTAGE_BASE_V
            + 1.2 * float(self.state_of_charge_pct)
            - 0.4 * resistance_excess
            - 0.3 * max(0.0, temperature - 25.0)
            + self.rng.uniform(-1.5, 1.5)
        )
        self.voltage_v = max(0.0, voltage)

        return {
            "vehicle_id": vehicle_pk,
            "component_id": component_pk,
            "state_of_charge_pct": round(self.state_of_charge_pct, 2),
            "battery_temperature_c": round(self.battery_temperature_c, 2),
            "charge_cycles": round(self.charge_cycles, 4),
            "internal_resistance_mohm": round(self.internal_resistance_mohm, 3),
            "voltage_v": round(self.voltage_v, 2),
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
