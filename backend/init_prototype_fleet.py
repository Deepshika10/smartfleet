"""Initialize the 4-vehicle prototype fleet (dry-run by default).

Target state: the four vehicles from ``simulator/live_fleet_config.json``
(LIVE-FLEET-01..04) each own exactly one component of every operational
type (Brake Pad, Tire, Engine Oil, Battery): 4 vehicles, 16 components.

Safety properties:
- Read-only inspection first; inserts only for missing records.
- Existing vehicles/components are matched and reused; IDs preserved.
- Deterministic serials ``{VEHICLE}-{BRK|TIR|OIL|BAT}-01`` for new rows.
- Serial conflicts and duplicate component types are REPORTED, never
  silently repaired (conflicting rows are left untouched).
- ``--dry-run`` (default) performs zero writes.
- ``--apply`` requires backup proof (``--backup-dump`` non-empty file, or
  ``SMARTFLEET_BACKUP_ATTESTED=1`` with ``--i-confirm-backup-exists``),
  inserts only missing rows inside one transaction, and never updates or
  deletes anything.

Usage:
    venv/bin/python backend/init_prototype_fleet.py --dry-run [--dsn URL]
    venv/bin/python backend/init_prototype_fleet.py --apply \\
        --backup-dump /path/to/pre_init.dump [--dsn URL]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

try:
    from dotenv import load_dotenv  # consistent with app.database.database
    load_dotenv()
except ImportError:
    pass

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.abspath(os.path.dirname(__file__))
for _p in (BACKEND_DIR, PROJECT_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CONFIG_PATH = os.path.join(PROJECT_ROOT, "simulator", "live_fleet_config.json")

COMPONENT_TYPES = ("Brake Pad", "Tire", "Engine Oil", "Battery")
SERIAL_SUFFIX = {
    "Brake Pad": "BRK-01",
    "Tire": "TIR-01",
    "Engine Oil": "OIL-01",
    "Battery": "BAT-01",
}

for _t in COMPONENT_TYPES:
    assert _t in SERIAL_SUFFIX


def load_fleet_config(path: str = CONFIG_PATH) -> list[dict]:
    with open(path, "r", encoding="utf-8") as handle:
        config = json.load(handle)
    vehicles = config.get("vehicles")
    if not isinstance(vehicles, list) or not vehicles:
        raise ValueError("fleet configuration contains no vehicles")
    return vehicles


def _check_backup(args: argparse.Namespace) -> tuple[bool, str]:
    dump = args.backup_dump
    if dump:
        if not os.path.isfile(dump):
            print(f"ERROR: backup dump not found: {dump}", file=sys.stderr)
            return False, "missing-dump"
        if not os.access(dump, os.R_OK):
            print(f"ERROR: backup dump not readable: {dump}", file=sys.stderr)
            return False, "unreadable-dump"
        if os.path.getsize(dump) == 0:
            print(f"ERROR: backup dump is empty: {dump}", file=sys.stderr)
            return False, "empty-dump"
        return True, f"dump-file:{dump}"
    if os.getenv("SMARTFLEET_BACKUP_ATTESTED") == "1" and args.i_confirm_backup_exists:
        return True, (
            "operator-attestation (SMARTFLEET_BACKUP_ATTESTED=1 with "
            "--i-confirm-backup-exists; no dump file verified)"
        )
    return False, "no-backup-proof"


def build_plan(config_vehicles: list[dict], db_vehicles: list[dict],
               db_components: list[dict]) -> dict:
    """Compute the init plan from desired config vs observed DB state.

    All inputs/outputs are plain dicts (no DB access) so this is unit
    testable. Never mutates its inputs.
    """
    by_vehicle_id = {v["vehicle_id"]: v for v in db_vehicles}
    comps_by_vehicle: dict[int, list[dict]] = {}
    for c in db_components:
        comps_by_vehicle.setdefault(c["vehicle_id"], []).append(c)

    plan: dict = {"vehicles_to_create": [], "components_to_create": [],
                  "reused_vehicles": [], "reused_components": [],
                  "conflicts": []}
    seen_types_global: dict[str, list] = {}
    for spec in config_vehicles:
        vid = spec["vehicle_id"]
        existing_v = by_vehicle_id.get(vid)
        if existing_v is None:
            plan["vehicles_to_create"].append(spec)
            vehicle_pk = None  # resolved at apply time
        else:
            vehicle_pk = existing_v["id"]
            plan["reused_vehicles"].append(
                {"vehicle_id": vid, "id": existing_v["id"]})

        # Index this DB vehicle's components by type; duplicates flagged.
        type_index: dict[str, list[dict]] = {}
        if vehicle_pk is not None:
            for c in comps_by_vehicle.get(vehicle_pk, []):
                type_index.setdefault(c["component_type"], []).append(c)
        for ctype, rows in type_index.items():
            if len(rows) > 1:
                plan["conflicts"].append({
                    "kind": "duplicate_component_type",
                    "vehicle_id": vid,
                    "component_type": ctype,
                    "component_ids": sorted(r["id"] for r in rows),
                    "detail": "multiple components of the same type; left untouched",
                })

        for ctype in COMPONENT_TYPES:
            rows = type_index.get(ctype, [])
            if rows:
                first = sorted(rows, key=lambda r: r["id"])[0]
                plan["reused_components"].append({
                    "vehicle_id": vid, "component_type": ctype,
                    "id": first["id"],
                    "component_serial_number": first.get("component_serial_number"),
                })
                continue
            serial = f"{vid}-{SERIAL_SUFFIX[ctype]}"
            clash = [c for c in db_components
                     if c.get("component_serial_number") == serial]
            if clash:
                plan["conflicts"].append({
                    "kind": "serial_conflict",
                    "vehicle_id": vid,
                    "component_type": ctype,
                    "serial": serial,
                    "detail": ("serial already used by component "
                               f"{clash[0]['id']} of vehicle "
                               f"{clash[0]['vehicle_id']}; left untouched"),
                })
                continue
            plan["components_to_create"].append({
                "vehicle_id": vid, "component_type": ctype,
                "component_serial_number": serial,
            })
        seen_types_global.setdefault(vid, [])
    return plan


def _print_plan(plan: dict) -> None:
    print(f"Vehicles to create: {len(plan['vehicles_to_create'])}")
    for spec in plan["vehicles_to_create"]:
        print(f"  + {spec['vehicle_id']} ({spec.get('vehicle_model')}, "
              f"{spec.get('manufacture_year')}, profile={spec.get('profile')})")
    print(f"Vehicles reused: {len(plan['reused_vehicles'])}")
    for v in plan["reused_vehicles"]:
        print(f"  = {v['vehicle_id']} (id={v['id']})")
    print(f"Components to create: {len(plan['components_to_create'])}")
    for c in plan["components_to_create"]:
        print(f"  + {c['vehicle_id']} / {c['component_type']} "
              f"(serial={c['component_serial_number']})")
    print(f"Components reused: {len(plan['reused_components'])}")
    print(f"Conflicts: {len(plan['conflicts'])}")
    for conflict in plan["conflicts"]:
        print(f"  ! [{conflict['kind']}] {conflict.get('vehicle_id')} / "
              f"{conflict.get('component_type')}: {conflict['detail']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default=os.getenv("DATABASE_URL"),
                        help="PostgreSQL DSN (default: $DATABASE_URL).")
    parser.add_argument("--config", default=CONFIG_PATH,
                        help="Path to live_fleet_config.json.")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true",
                        default=True,
                        help="Inspect and print the plan without writing (default).")
    parser.add_argument("--apply", dest="dry_run", action="store_false",
                        help="Insert missing vehicles/components.")
    parser.add_argument("--backup-dump", default=None,
                        help="Required for --apply: non-empty pg_dump file.")
    parser.add_argument("--i-confirm-backup-exists", action="store_true",
                        help="Manual backup attestation (with SMARTFLEET_BACKUP_ATTESTED=1).")
    args = parser.parse_args(argv)

    if not args.dsn:
        print("ERROR: no DSN supplied and $DATABASE_URL is unset.",
              file=sys.stderr)
        return 2

    try:
        config_vehicles = load_fleet_config(args.config)
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot load fleet config: {exc}", file=sys.stderr)
        return 2

    # Validate component types against the registry before touching the DB.
    from app.components.registry import get_spec, is_operational
    for ctype in COMPONENT_TYPES:
        try:
            spec = get_spec(ctype)
        except Exception as exc:  # noqa: BLE001 - fail fast on unknown type
            print(f"ERROR: component type {ctype!r} not registered: {exc}",
                  file=sys.stderr)
            return 2
        if not is_operational(ctype):
            print(f"ERROR: component type {ctype!r} is not operational; "
                  f"refusing to seed.", file=sys.stderr)
            return 2
        _ = spec

    try:
        import psycopg2  # type: ignore
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
    except ImportError:
        print("ERROR: SQLAlchemy/psycopg2 are required.", file=sys.stderr)
        return 2

    from app.database.database import Base  # noqa: E402
    from app.models.component import Component  # noqa: E402
    from app.models.vehicle import Vehicle  # noqa: E402

    engine = create_engine(
        "postgresql+psycopg2://",
        creator=lambda: psycopg2.connect(args.dsn),
    )
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    try:
        db_vehicles = [
            {"id": v.id, "vehicle_id": v.vehicle_id,
             "vehicle_model": v.vehicle_model,
             "manufacture_year": v.manufacture_year, "mileage": v.mileage}
            for v in db.query(Vehicle).all()
        ]
        db_components = [
            {"id": c.id, "vehicle_id": c.vehicle_id,
             "component_type": c.component_type,
             "component_serial_number": c.component_serial_number}
            for c in db.query(Component).all()
        ]
    finally:
        db.close()

    print(f"Existing vehicles: {len(db_vehicles)}")
    by_vehicle_pk = {v["id"]: v["vehicle_id"] for v in db_vehicles}
    counts: dict[str, dict[str, int]] = {}
    for c in db_components:
        label = by_vehicle_pk.get(c["vehicle_id"], f"<id {c['vehicle_id']}>")
        counts.setdefault(label, {}).setdefault(c["component_type"], 0)
        counts[label][c["component_type"]] += 1
    for label in sorted(counts):
        print(f"  {label}: {counts[label]}")

    plan = build_plan(config_vehicles, db_vehicles, db_components)
    _print_plan(plan)
    total_components = (len(plan["reused_components"])
                        + len(plan["components_to_create"]))
    print(f"Expected final state: 4 vehicles, "
          f"{total_components} prototype component instances "
          f"({len(plan['components_to_create'])} to create, "
          f"{len(plan['reused_components'])} reused).")

    if args.dry_run:
        print("Dry-run mode: no database records were inserted or modified.")
        return 0

    may_modify, backup_mode = _check_backup(args)
    if not may_modify:
        print("ERROR: refusing to apply without backup proof. Supply "
              "--backup-dump <non-empty dump file>, or set "
              "SMARTFLEET_BACKUP_ATTESTED=1 with --i-confirm-backup-exists.",
              file=sys.stderr)
        return 2
    print(f"Backup evidence: {backup_mode}.")

    db = session_factory()
    try:
        with db.begin():
            id_by_vehicle_id = {v.vehicle_id: v.id
                                for v in db.query(Vehicle).all()}
            for spec in plan["vehicles_to_create"]:
                v = Vehicle(vehicle_id=spec["vehicle_id"],
                            vehicle_model=spec.get("vehicle_model", "Unknown"),
                            manufacture_year=spec.get("manufacture_year"),
                            mileage=spec.get("start_mileage_km", 0.0))
                db.add(v)
                db.flush()  # assign PK within the transaction
                id_by_vehicle_id[v.vehicle_id] = v.id
                print(f"  created vehicle {v.vehicle_id} (id={v.id})")
            # Re-check duplicates inside the transaction (race-safe).
            for item in plan["components_to_create"]:
                vid = item["vehicle_id"]
                vehicle_pk = id_by_vehicle_id.get(vid)
                if vehicle_pk is None:
                    raise RuntimeError(
                        f"vehicle {vid!r} missing at apply time; aborting")
                dup = db.query(Component).filter(
                    Component.vehicle_id == vehicle_pk,
                    Component.component_type == item["component_type"],
                ).first()
                if dup is not None:
                    raise RuntimeError(
                        f"component {vid}/{item['component_type']} appeared "
                        f"(id={dup.id}); aborting without partial writes")
                serial_clash = db.query(Component).filter(
                    Component.component_serial_number
                    == item["component_serial_number"]).first()
                if serial_clash is not None:
                    raise RuntimeError(
                        f"serial {item['component_serial_number']} taken by "
                        f"component id={serial_clash.id}; aborting")
                c = Component(vehicle_id=vehicle_pk,
                              component_type=item["component_type"],
                              component_serial_number=item[
                                  "component_serial_number"],
                              current_status="HEALTHY")
                db.add(c)
                db.flush()
                print(f"  created component {vid}/{item['component_type']} "
                      f"(id={c.id}, serial={c.component_serial_number})")
    except Exception as exc:  # noqa: BLE001 - report, transaction rolls back
        print(f"ERROR: apply failed and was rolled back: {exc}",
              file=sys.stderr)
        return 1
    finally:
        db.close()
    print("Apply complete: only missing records were inserted; nothing "
          "updated or deleted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
