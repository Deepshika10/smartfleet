"""Additive PostgreSQL migration: dedicated Tire telemetry columns.

Adds four nullable columns to ``sensor_reading`` and backfills historical
Tire rows from the Stage-1 carrier columns:

- ``tread_depth_mm``    <- ``thickness``
- ``tire_temperature_c`` <- ``temperature``

Pressure and alignment are never invented; they stay NULL when unavailable.
Brake Pad (and any non-Tire) rows are never modified. Legacy carrier values
are preserved (never nulled, never overwritten).

Safety requirements:
- Requires a non-empty, readable PostgreSQL dump file via
  ``--backup-dump <path>`` before doing anything.
- ``SMARTFLEET_BACKUP_ATTESTED=1`` is supported ONLY as an explicitly
  documented manual operator attestation ("I verified a backup exists"),
  not as proof of a backup. When only the attestation is supplied (no dump
  file), the script inspects and reports but refuses to modify data unless
  ``--i-confirm-backup-exists`` is also passed.
- Idempotent: ``ADD COLUMN IF NOT EXISTS`` per column; backfill UPDATEs are
  guarded by ``IS NULL`` on each destination column, so reruns are no-ops.
- Partial failures: each column addition commits independently; backfill is
  one transaction per destination column; nothing is dropped or deleted.

Rollback limitation: ``ALTER TABLE sensor_reading DROP COLUMN ...`` is only
lossless BEFORE new Tire data has been written exclusively into the
dedicated columns (i.e. with NULL carriers). After cutover, dropping the
columns destroys data that exists nowhere else. Keep the pre-migration dump
until the release is verified.

Usage (dev only, with explicit approval):
    venv/bin/python backend/migrate_tire_columns.py --dsn "$DATABASE_URL" \\
        --backup-dump /path/to/pre_migration.dump
"""

from __future__ import annotations

import argparse
import os
import sys


NEW_COLUMNS = (
    ("tread_depth_mm", "FLOAT"),
    ("tire_pressure_psi", "FLOAT"),
    ("tire_temperature_c", "FLOAT"),
    ("alignment_status", "VARCHAR"),
)

# (destination, source) pairs for the carrier backfill.
BACKFILL_PAIRS = (
    ("tread_depth_mm", "thickness"),
    ("tire_temperature_c", "temperature"),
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

        if args.check_only:
            print("Check-only mode: no DDL or backfill executed.")
            return 0

        # --- Additive, idempotent DDL: one statement per column.
        added: list[str] = []
        already: list[str] = []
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

        # --- Backfill, one destination column per transaction, NULL-guarded.
        backfilled: dict[str, int] = {}
        for dest, src in BACKFILL_PAIRS:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {T} r SET {dest} = r.{src}
                    FROM {C} c
                    WHERE r.component_id = c.id
                      AND c.component_type = 'Tire'
                      AND r.{dest} IS NULL
                      AND r.{src} IS NOT NULL;
                    """
                )
                backfilled[dest] = cur.rowcount
                print(f"Backfilled {dest} <- {src}: {cur.rowcount} rows.")

        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT c.component_type, COUNT(*)
                FROM {T} r JOIN {C} c ON r.component_id = c.id
                GROUP BY c.component_type ORDER BY 1;
                """
            )
            print(f"Rows by component type (after): {cur.fetchall()}")
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T} r
                JOIN {C} c ON r.component_id = c.id
                WHERE c.component_type = 'Tire'
                  AND r.thickness IS NULL AND r.tread_depth_mm IS NULL;
                """
            )
            no_tread = cur.fetchone()[0]
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T} r
                JOIN {C} c ON r.component_id = c.id
                WHERE c.component_type = 'Tire'
                  AND r.temperature IS NULL AND r.tire_temperature_c IS NULL;
                """
            )
            no_temp = cur.fetchone()[0]
            if no_tread or no_temp:
                print(
                    "WARNING: Tire rows with unavailable legacy values "
                    f"(no tread carrier: {no_tread}; no temp carrier: {no_temp}). "
                    "Dedicated columns left NULL; manual review advised. "
                    "Migration itself succeeded."
                )
            else:
                print("All Tire rows carry dedicated tread/temperature values.")
    finally:
        conn.close()
    print("Migration complete. No rows deleted; carriers preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
