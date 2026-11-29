"""Safe, explicit reset utility for SmartFleet demo data.

This script only truncates the whitelisted SmartFleet application tables.
It never touches unrelated tables, model files, source code, or simulators.

Examples:
  Dry run only:
    python simulator/reset_demo_data.py --dry-run

  Backup and reset (requires explicit confirmation):
    python simulator/reset_demo_data.py --backup --confirm

  Reset without backup (not recommended):
    python simulator/reset_demo_data.py --confirm --no-backup
"""

import argparse
import os
import subprocess
import sys
from datetime import datetime
from urllib.parse import urlparse

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("ERROR: DATABASE_URL is not set in .env")
    sys.exit(1)

# Whitelist of SmartFleet application tables only. These are truncated in one
# transaction. Unlisted tables are never touched.
APPLICATION_TABLES = [
    "vehicles",
    "components",
    "sensor_reading",
    "digital_twin_states",
    "rul_predictions",
    "rul_uncertainty",
    "failure_probability",
    "health_assessments",
    "maintenance_recommendations",
    "cost_forecasts",
    "vendor_recommendations",
    "procurement_requests",
    "procurement_audit_events",
    "notifications",
    "notification_runs",
]

TRUNCATE_SQL = "TRUNCATE TABLE " + ", ".join(APPLICATION_TABLES) + " RESTART IDENTITY CASCADE"


def parse_db_target(database_url):
    parsed = urlparse(database_url)
    if parsed.scheme not in ("postgresql", "postgresql+psycopg2"):
        print(f"ERROR: Unsupported database scheme: {parsed.scheme}")
        sys.exit(1)
    db_name = (parsed.path or "").lstrip("/")
    if not db_name:
        print("ERROR: DATABASE_URL does not contain a database name")
        sys.exit(1)
    return {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "user": parsed.username,
        "database": db_name,
    }


def get_table_counts(conn):
    counts = {}
    for table in APPLICATION_TABLES:
        counts[table] = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
    return counts


def list_all_tables(conn):
    rows = conn.execute(text("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name
    """)).fetchall()
    return [r[0] for r in rows]


def verify_target(target, expected_db):
    if target["database"] != expected_db:
        print("ERROR: Target database name does not match the expected demo database.")
        print(f"  Target database:   {target['database']}")
        print(f"  Expected database: {expected_db}")
        print("Aborting to avoid touching an unrelated database.")
        sys.exit(1)
    print("Verified target database:")
    print(f"  host:     {target['host']}")
    print(f"  port:     {target['port']}")
    print(f"  user:     {target['user']}")
    print(f"  database: {target['database']}")


def dry_run(engine, target):
    with engine.connect() as conn:
        all_tables = set(list_all_tables(conn))
        missing = [t for t in APPLICATION_TABLES if t not in all_tables]
        if missing:
            print("ERROR: Required application tables are missing:")
            for table in missing:
                print(f"  - {table}")
            print("Run backend/create_tables.py first, then retry the dry run.")
            sys.exit(1)

        counts = get_table_counts(conn)
        print("\nDry run: tables that would be truncated")
        print("-" * 60)
        total = 0
        for table in APPLICATION_TABLES:
            print(f"  {table:<32} {counts[table]:>10} rows")
            total += counts[table]
        print("-" * 60)
        print(f"  {'TOTAL':<32} {total:>10} rows")

        untouched = sorted(all_tables - set(APPLICATION_TABLES))
        if untouched:
            print("\nTables that would NOT be touched:")
            for table in untouched:
                print(f"  - {table}")
        else:
            print("\nNo additional public tables found.")

        print("\nNo changes were made. This was a dry run.")


def perform_backup(database_url, backup_dir):
    if not os.path.exists("pg_dump") and subprocess.run(
            ["which", "pg_dump"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
        print("ERROR: pg_dump was not found. Install PostgreSQL client tools or run the backup manually.")
        sys.exit(1)

    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.abspath(os.path.join(backup_dir, f"smartfleet_backup_{timestamp}.sql"))
    print(f"Creating backup: {backup_path}")

    result = subprocess.run(
        ["pg_dump", database_url, "-f", backup_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        print("ERROR: Database backup failed.")
        if result.stderr:
            print(result.stderr.strip())
        sys.exit(1)
    print("Backup completed successfully.")
    return backup_path


def reset_database(engine, target):
    with engine.begin() as conn:
        all_tables = set(list_all_tables(conn))
        missing = [t for t in APPLICATION_TABLES if t not in all_tables]
        if missing:
            print("ERROR: Required application tables are missing:")
            for table in missing:
                print(f"  - {table}")
            print("Transaction aborted. No changes were made.")
            sys.exit(1)

        before_counts = get_table_counts(conn)
        print("\nRecord counts before reset:")
        for table in APPLICATION_TABLES:
            print(f"  {table:<32} {before_counts[table]:>10} rows")

        print("\nExecuting transactional reset...")
        conn.execute(text(TRUNCATE_SQL))

        after_counts = get_table_counts(conn)
        print("\nRecord counts after reset:")
        for table in APPLICATION_TABLES:
            print(f"  {table:<32} {after_counts[table]:>10} rows")

        if any(after_counts[table] != 0 for table in APPLICATION_TABLES):
            raise RuntimeError("Reset verification failed: one or more application tables still contain rows.")

    print("\nTransactional reset completed and verified.")


def main():
    parser = argparse.ArgumentParser(description="Reset SmartFleet demo data safely")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show affected tables and counts without changing data")
    parser.add_argument("--confirm", action="store_true",
                        help="Required for actual deletion/reset")
    parser.add_argument("--backup", action="store_true",
                        help="Create a pg_dump backup before reset")
    parser.add_argument("--no-backup", action="store_true",
                        help="Skip backup (not recommended)")
    parser.add_argument("--expected-db", default="smartfleet",
                        help="Expected database name (default: smartfleet)")
    parser.add_argument("--backup-dir", default="backups",
                        help="Directory for backup files (default: backups)")
    args = parser.parse_args()

    target = parse_db_target(DATABASE_URL)
    verify_target(target, args.expected_db)

    engine = create_engine(DATABASE_URL)

    if args.dry_run:
        dry_run(engine, target)
        return 0

    if not args.confirm:
        print("\nERROR: This is a destructive operation.")
        print("Re-run with --confirm to execute the reset.")
        print("Use --dry-run first to inspect the affected data.")
        return 1

    if args.backup and args.no_backup:
        print("ERROR: --backup and --no-backup cannot both be used.")
        return 1

    if not args.no_backup:
        # Backup is mandatory unless explicitly skipped.
        perform_backup(DATABASE_URL, args.backup_dir)
    else:
        print("WARNING: Backup skipped because --no-backup was provided.")

    try:
        reset_database(engine, target)
    except Exception as exc:  # noqa: BLE001
        print(f"\nERROR: Reset failed and was rolled back: {exc}")
        return 1

    print("\nReset succeeded. Next, seed the 4 demo vehicles with:")
    print("  python simulator/fleet_simulator.py --config simulator/live_fleet_config.json --readings 30 --seed 42")
    return 0


if __name__ == "__main__":
    sys.exit(main())
