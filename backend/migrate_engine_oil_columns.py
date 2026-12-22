"""Additive PostgreSQL migration: dedicated Engine Oil telemetry columns.

Adds five nullable columns to ``sensor_reading``:

- ``oil_temperature_c`` (FLOAT)
- ``oil_viscosity_cst`` (FLOAT)
- ``oil_pressure_bar`` (FLOAT)
- ``oil_contamination_pct`` (FLOAT)
- ``engine_hours`` (FLOAT)

No backfill is performed: Engine Oil was never operational before this
phase, so no legitimate historical Engine Oil telemetry exists and no
carrier columns were ever used for oil data. If rows joined to an
``Engine Oil`` component are found, their IDs are reported and the new
columns are left NULL for manual review. Brake Pad, Tire, and any other
records are never modified. No values are invented, overwritten, or
deleted.

Rollback limitation: ``ALTER TABLE sensor_reading DROP COLUMN ...`` is only
lossless BEFORE new Engine Oil data has been written exclusively into the
dedicated columns. After cutover, dropping the columns destroys data that
exists nowhere else. Keep the pre-migration dump until the release is
verified.

Usage (dev only, with explicit approval):
    venv/bin/python backend/migrate_engine_oil_columns.py --dsn "$DATABASE_URL" \\
        --backup-dump /path/to/pre_migration.dump
"""

from __future__ import annotations

import argparse
import os
import sys


NEW_COLUMNS = (
    ("oil_temperature_c", "FLOAT"),
    ("oil_viscosity_cst", "FLOAT"),
    ("oil_pressure_bar", "FLOAT"),
    ("oil_contamination_pct", "FLOAT"),
    ("engine_hours", "FLOAT"),
)

TABLE = "sensor_reading"


def _fail(msg: str) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return 2


def _check_backup(args: argparse.Namespace) -> tuple[bool, str]:
    """Return (may_modify, mode_description)."""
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", required=True, help="PostgreSQL DSN (psycopg2).")
    parser.add_argument(
        "--backup-dump",
        default=None,
        help="Path to a non-empty, readable pg_dump file taken before migration.",
    )
    parser.add_argument(
        "--i-confirm-backup-exists",
        action="store_true",
        help="Manual operator attestation that a verified backup exists. "
        "Only honored together with SMARTFLEET_BACKUP_ATTESTED=1, and the "
        "attestation (not a verified dump) is recorded in the output.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Inspect and report without modifying anything.",
    )
    parser.add_argument(
        "--schema",
        default="public",
        help="Database schema containing the tables (default: public). "
        "Integration tests use an isolated schema.",
    )
    args = parser.parse_args(argv)

    try:
        import psycopg2  # type: ignore
    except ImportError:
        return _fail("psycopg2 is required (pip install psycopg2-binary).")

    may_modify, backup_mode = _check_backup(args)
    if args.check_only:
        print(f"Backup evidence: {backup_mode} (check-only: no writes).")
    elif not may_modify:
        return _fail(
            "refusing to modify data without backup proof. Supply "
            "--backup-dump <non-empty dump file>, or set "
            "SMARTFLEET_BACKUP_ATTESTED=1 with --i-confirm-backup-exists "
            "as a manual attestation."
        )
    else:
        print(f"Backup evidence: {backup_mode}.")

    conn = psycopg2.connect(args.dsn)
    conn.autocommit = True
    schema = args.schema
    if not schema.replace("_", "").isalnum():
        return _fail(f"invalid schema name: {schema!r}")
    T = f'"{schema}"."{TABLE}"'
    C = f'"{schema}"."components"'
    try:
        with conn.cursor() as cur:
            # --- Inspect dialect / table / columns before modifying anything.
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
            print(f"Server: {version}")
            if "PostgreSQL" not in version:
                return _fail("migration is PostgreSQL-specific; refusing on other dialect.")

            cur.execute(
                "SELECT to_regclass(%s);", (f"{schema}.{TABLE}",)
            )
            if cur.fetchone()[0] is None:
                return _fail(f"table {schema}.{TABLE} does not exist.")

            cur.execute(
                """
                SELECT column_name, data_type FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s;
                """,
                (schema, TABLE,),
            )
            existing = {row[0]: row[1] for row in cur.fetchall()}
            print(f"Existing columns: {sorted(existing)}")

            for col, _ in NEW_COLUMNS:
                status = "already present" if col in existing else "missing"
                print(f"  {col}: {status}")

            cur.execute(
                f"""
                SELECT c.component_type, COUNT(*)
                FROM {T} r JOIN {C} c ON r.component_id = c.id
                GROUP BY c.component_type ORDER BY 1;
                """
            )
            print(f"Rows by component type (before): {cur.fetchall()}")

            # Report any pre-existing Engine Oil rows; never backfill them.
            cur.execute(
                f"""
                SELECT r.id FROM {T} r
                JOIN {C} c ON r.component_id = c.id
                WHERE c.component_type = 'Engine Oil'
                ORDER BY r.id;
                """
            )
            oil_rows = [row[0] for row in cur.fetchall()]
            if oil_rows:
                print(
                    "NOTE: pre-existing Engine Oil rows found "
                    f"(ids: {oil_rows}). New columns will be left NULL "
                    "for manual review; no values invented or copied."
                )
            else:
                print("No pre-existing Engine Oil rows (expected: none).")

        if args.check_only:
            print("Check-only mode: no DDL executed.")
            return 0

        # --- Additive, idempotent DDL: one statement per column.
        added: list[str] = []
        with conn.cursor() as cur:
            for col, coltype in NEW_COLUMNS:
                cur.execute(
                    f'ALTER TABLE {T} ADD COLUMN IF NOT EXISTS {col} {coltype};'
                )
                # IF NOT EXISTS gives no reliable rowcount; re-inspect.
                cur.execute(
                    """
                    SELECT 1 FROM information_schema.columns
                    WHERE table_schema=%s AND table_name=%s AND column_name=%s;
                    """,
                    (schema, TABLE, col),
                )
                assert cur.fetchone() is not None
                added.append(col)
        print(f"Columns ensured: {added} (each via ADD COLUMN IF NOT EXISTS).")

        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT c.component_type, COUNT(*)
                FROM {T} r JOIN {C} c ON r.component_id = c.id
                GROUP BY c.component_type ORDER BY 1;
                """
            )
            print(f"Rows by component type (after): {cur.fetchall()}")
            # Confirm no non-oil row gained oil values (all writes were DDL).
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T} r
                JOIN {C} c ON r.component_id = c.id
                WHERE c.component_type <> 'Engine Oil'
                  AND (r.oil_temperature_c IS NOT NULL
                    OR r.oil_viscosity_cst IS NOT NULL
                    OR r.oil_pressure_bar IS NOT NULL
                    OR r.oil_contamination_pct IS NOT NULL
                    OR r.engine_hours IS NOT NULL);
                """
            )
            leaked = cur.fetchone()[0]
            if leaked:
                print(
                    f"WARNING: {leaked} non-Engine-Oil rows carry oil values; "
                    "manual review advised. Migration DDL itself succeeded."
                )
            else:
                print("No Brake Pad / Tire rows carry Engine Oil values.")
    finally:
        conn.close()
    print("Migration complete. No rows deleted; no values invented or overwritten.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
