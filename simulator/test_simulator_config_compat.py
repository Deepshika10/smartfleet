"""Focused tests for R1 compatibility fixes: multi-component simulator
configuration and vehicle-level profile enforcement.

Run: venv/bin/python simulator/test_simulator_config_compat.py
Uses an isolated in-memory SQLite database; never touches live config files
(_load_config is monkeypatched) or any development database.
"""
import copy
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(PROJECT_ROOT, "backend")
for path in (BACKEND_DIR, PROJECT_ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.database import Base
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.vehicle import Vehicle
from app.services import simulator_service as sim_svc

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


def expect_value_error(name, fn, fragment=""):
    try:
        fn()
    except ValueError as exc:
        check(name, fragment in str(exc), str(exc)[:120])
        return
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"wrong error: {type(exc).__name__}: {exc}")
        return
    check(name, False, "no error raised")


def expect_http(name, fn, expected_status, fragment=""):
    try:
        fn()
    except HTTPException as exc:
        check(name, exc.status_code == expected_status and fragment in str(exc.detail),
              f"got={exc.status_code} {str(exc.detail)[:120]}")
        return
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"wrong error: {type(exc).__name__}: {exc}")
        return
    check(name, False, "no error raised")


sim_svc._load_config = lambda: {
    "V-SINGLE": {"vehicle_id": "V-SINGLE", "profile": "moderate",
                 "start_thickness_mm": 10.0, "start_mileage_km": 0.0},
    "V-MULTI": {"vehicle_id": "V-MULTI", "profile": "heavy",
                "start_thickness_mm": 9.0, "start_mileage_km": 100.0},
}

engine = create_engine("sqlite:///:memory:")
TestingSession = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
db = TestingSession()

v_single = Vehicle(vehicle_id="V-SINGLE", vehicle_model="M",
                   manufacture_year=2020, mileage=0.0)
v_multi = Vehicle(vehicle_id="V-MULTI", vehicle_model="M",
                  manufacture_year=2021, mileage=0.0)
db.add_all([v_single, v_multi])
db.commit()
c_brake = Component(vehicle_id=v_single.id, component_type="Brake Pad",
                    component_serial_number="C-BRK-1")
c_m_brake = Component(vehicle_id=v_multi.id, component_type="Brake Pad",
                      component_serial_number="C-MBRK-1")
c_m_tire = Component(vehicle_id=v_multi.id, component_type="Tire",
                     component_serial_number="C-MTIR-1")
c_m_oil = Component(vehicle_id=v_multi.id, component_type="Engine Oil",
                    component_serial_number="C-MOIL-1")
c_m_batt = Component(vehicle_id=v_multi.id, component_type="Battery",
                     component_serial_number="C-MBAT-1")
db.add_all([c_brake, c_m_brake, c_m_tire, c_m_oil, c_m_batt])
db.commit()

print("Configuration: single-component parity")
cfg = sim_svc.get_simulator_config(db)
check("top-level keys preserved",
      set(cfg.keys()) >= {"vehicles", "components", "profiles", "scenarios"})
single = next(v for v in cfg["vehicles"] if v["vehicle_id"] == "V-SINGLE")
check("single-type entry unchanged",
      single["component_type"] == "Brake Pad"
      and single["component_id"] is None
      and single["profile"] == "moderate"
      and set(single.keys()) == {"vehicle_id", "profile", "start_thickness_mm",
                                 "start_mileage_km", "component_type",
                                 "component_id"})

print("Configuration: multi-component ambiguity")
multi = next(v for v in cfg["vehicles"] if v["vehicle_id"] == "V-MULTI")
check("multi-type entry explicit null ambiguity",
      multi["component_type"] is None and multi["component_id"] is None)
check("other vehicle-entry keys intact",
      multi["profile"] == "heavy"
      and abs(float(multi["start_mileage_km"]) - 100.0) < 1e-9)
matrix = [e for e in cfg["components"] if e["vehicle_id"] == "V-MULTI"]
check("components[] has all four instances", len(matrix) == 4,
      str(sorted((m["component_id"], m["component_type"]) for m in matrix)))
check("components[] correct linkage and profile",
      all(m["profile"] == "heavy" for m in matrix)
      and {m["component_type"] for m in matrix}
      == {"Brake Pad", "Tire", "Engine Oil", "Battery"}
      and {m["component_id"] for m in matrix}
      == {c_m_brake.id, c_m_tire.id, c_m_oil.id, c_m_batt.id})
single_matrix = [e for e in cfg["components"] if e["vehicle_id"] == "V-SINGLE"]
check("components[] covers single-type vehicle too",
      len(single_matrix) == 1
      and single_matrix[0]["component_id"] == c_brake.id
      and single_matrix[0]["component_type"] == "Brake Pad")
check("component entry keys exact",
      set(matrix[0].keys()) == {"vehicle_id", "component_id", "component_type",
                                "profile", "start_thickness_mm",
                                "start_mileage_km"})

print("Configuration: selection and errors unchanged")
cfg_sel = sim_svc.get_simulator_config(db, component_id=c_m_tire.id)
sel_entry = next(v for v in cfg_sel["vehicles"] if v["vehicle_id"] == "V-MULTI")
check("selection resolves exact component",
      sel_entry["component_type"] == "Tire"
      and sel_entry["component_id"] == c_m_tire.id)
expect_value_error("unknown component rejected",
                   lambda: sim_svc.get_simulator_config(db, component_id=999999),
                   "not found")
v_stray = Vehicle(vehicle_id="V-STRAY", vehicle_model="M",
                  manufacture_year=2022, mileage=0.0)
db.add(v_stray)
db.commit()
c_stray = Component(vehicle_id=v_stray.id, component_type="Tire",
                    component_serial_number="C-STRAY-1")
db.add(c_stray)
db.commit()
expect_value_error("component of unconfigured vehicle rejected",
                   lambda: sim_svc.get_simulator_config(db, component_id=c_stray.id),
                   "not belong to a configured vehicle")
expect_value_error("selection without db rejected",
                   lambda: sim_svc.get_simulator_config(None, component_id=1),
                   "requires database access")
db.delete(c_stray)
db.delete(v_stray)
db.commit()

print("Configuration: db=None legacy")
legacy = sim_svc.get_simulator_config(None)
check("legacy defaults preserved",
      all(v["component_type"] == "Brake Pad" for v in legacy["vehicles"])
      and legacy["components"] == [])

print("Profile enforcement: matched profiles work")
out_b = sim_svc.run_simulation_tick(db, v_single.id, c_brake.id,
                                    profile="moderate", scenario="normal", seed=7)
check("brake matched tick works", out_b["reading_count"] == 1)
out_t = sim_svc.run_simulation_tick(db, v_multi.id, c_m_tire.id,
                                    profile="heavy", scenario="normal", seed=7)
check("tire matched tick works", out_t["reading_count"] == 1)
out_o = sim_svc.run_simulation_tick(db, v_multi.id, c_m_oil.id,
                                    profile="heavy", scenario="normal", seed=7)
check("oil matched tick works", out_o["reading_count"] == 1)
out_e = sim_svc.run_simulation_tick(db, v_multi.id, c_m_batt.id,
                                    profile="heavy", scenario="normal", seed=7)
check("battery matched tick works", out_e["reading_count"] == 1)

print("Profile enforcement: off-profile ticks rejected")
expect_http("brake off-profile rejected (unchanged)",
            lambda: sim_svc.run_simulation_tick(db, v_single.id, c_brake.id,
                                                profile="heavy", scenario="normal",
                                                seed=7), 422, "does not match")
expect_http("tire off-profile rejected",
            lambda: sim_svc.run_simulation_tick(db, v_multi.id, c_m_tire.id,
                                                profile="moderate", scenario="normal",
                                                seed=7), 422, "does not match")
expect_http("oil off-profile rejected",
            lambda: sim_svc.run_simulation_tick(db, v_multi.id, c_m_oil.id,
                                                profile="moderate", scenario="normal",
                                                seed=7), 422, "does not match")
expect_http("battery off-profile rejected",
            lambda: sim_svc.run_simulation_tick(db, v_multi.id, c_m_batt.id,
                                                profile="moderate", scenario="normal",
                                                seed=7), 422, "does not match")

print("Profile enforcement: accelerated scenarios unchanged")
out_acc = sim_svc.run_simulation_tick(db, v_single.id, c_brake.id,
                                      profile="moderate", scenario="accelerated",
                                      seed=7)
check("brake accelerated works", out_acc["reading_count"] == 2)
out_acc_t = sim_svc.run_simulation_tick(db, v_multi.id, c_m_tire.id,
                                        profile="heavy", scenario="accelerated",
                                        seed=7)
check("tire accelerated works", out_acc_t["reading_count"] == 2)
out_acc_o = sim_svc.run_simulation_tick(db, v_multi.id, c_m_oil.id,
                                        profile="heavy", scenario="accelerated",
                                        seed=7)
check("oil accelerated works (no KeyError)", out_acc_o["reading_count"] == 2)
out_acc_e = sim_svc.run_simulation_tick(db, v_multi.id, c_m_batt.id,
                                        profile="heavy", scenario="accelerated",
                                        seed=7)
check("battery accelerated works (no KeyError)", out_acc_e["reading_count"] == 2)

db.close()

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
