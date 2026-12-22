"""Additive PostgreSQL migration: generalized Health Assessment metadata.

Prepares ``health_assessments`` for Tire, Engine Oil and Battery while
preserving every existing Brake Pad row and value.

Adds nullable columns:
- predicted_rul_unit : native RUL unit for the row (``days`` / ``km`` /
  ``engine_hours`` / ``charge_cycles``). Legacy Brake Pad rows are days.
- health_context     : JSON-encoded normalized Stage 1/Stage 2 context
  (indicators, abnormal flags, explanations, data-quality, prediction,
  degradation). TEXT keeps SQLite + PostgreSQL compatibility.

Relaxes ``confidence`` to NULL so an honest INSUFFICIENT_DATA assessment can be
stored without fabricating a confidence label. Brake Pad always populates it.
Existing numeric values are never rewritten.

Backfill policy:
- ``predicted_rul_unit`` is set to ``days`` only for rows whose ``component_id``
  resolves to exactly one ``components`` row of type ``Brake Pad``. No unit is
  ever guessed for any other component type; those rows are left NULL.

Safety (mirrors the existing telemetry / Digital Twin migrations):
- Requires a non-empty, readable PostgreSQL dump via ``--backup-dump``.
- ``SMARTFLEET_BACKUP_ATTESTED=1`` is honored only with
  ``--i-confirm-backup-exists`` as a manual operator attestation.
- Idempotent: ``ADD COLUMN IF NOT EXISTS``, ``DROP NOT NULL`` and
  NULL-guarded backfill make reruns no-ops.
- ``--check-only`` inspects and reports without any writes. It references only
  columns that already exist on the original schema.

Usage (dev only, with explicit approval):
    venv/bin/python backend/migrate_health_assessment_columns.py \\
        --dsn "$DATABASE_URL" --backup-dump /path/to/pre_migration.dump
"""

from __future__ import annotations

import argparse
import os
import sys


NEW_COLUMNS = (
    ("predicted_rul_unit", "VARCHAR(32)"),
    ("health_context", "TEXT"),
)

NULLABLE_COLUMNS = ("confidence",)

TABLE = "health_assessments"
COMPONENTS = "components"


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
        help="Manual operator attestation that a verified backup exists. Only "
        "honored together with SMARTFLEET_BACKUP_ATTESTED=1.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Inspect and report without modifying anything.",
    )
    parser.add_argument(
        "--schema",
        default="public",
        help="Database schema containing the tables (default: public).",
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
    C = f'"{schema}"."{COMPONENTS}"'

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
            print(f"Server: {version}")
            if "PostgreSQL" not in version:
                return _fail("migration is PostgreSQL-specific; refusing on other dialect.")

            cur.execute("SELECT to_regclass(%s);", (f"{schema}.{TABLE}",))
            if cur.fetchone()[0] is None:
                return _fail(f"table {schema}.{TABLE} does not exist.")
            cur.execute("SELECT to_regclass(%s);", (f"{schema}.{COMPONENTS}",))
            if cur.fetchone()[0] is None:
                return _fail(f"table {schema}.{COMPONENTS} does not exist.")

            cur.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = %s AND table_name = %s;
                """,
                (schema, TABLE,),
            )
            existing = {row[0]: (row[1], row[2]) for row in cur.fetchall()}
            print(f"Existing columns: {sorted(existing)}")

            for col, _ in NEW_COLUMNS:
                status = "already present" if col in existing else "missing"
                print(f"  {col}: {status}")
            for col in NULLABLE_COLUMNS:
                info = existing.get(col)
                print(
                    f"  {col}: "
                    + ("missing" if info is None else f"nullable={info[1]}")
                )

        if args.check_only:
            print("Check-only mode: no DDL or backfill executed.")
            return 0

        with conn.cursor() as cur:
            for col, coltype in NEW_COLUMNS:
                cur.execute(
                    f"ALTER TABLE {T} ADD COLUMN IF NOT EXISTS {col} {coltype};"
                )
            print(f"Columns ensured: {[c for c, _ in NEW_COLUMNS]}.")
            for col in NULLABLE_COLUMNS:
                cur.execute(
                    f"ALTER TABLE {T} ALTER COLUMN {col} DROP NOT NULL;"
                )
            print(f"NOT NULL relaxed on: {list(NULLABLE_COLUMNS)}.")

        # --- Backfill unit only through the reliable Brake Pad join.
        with conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE {T} ha SET predicted_rul_unit = 'days'
                FROM {C} c
                WHERE ha.component_id = c.id
                  AND ha.predicted_rul_unit IS NULL
                  AND c.component_type = 'Brake Pad';
                """
            )
            print(f"Backfilled predicted_rul_unit='days': {cur.rowcount} rows.")

        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T}
                WHERE predicted_rul_unit IS NULL
                  AND predicted_rul IS NOT NULL;
                """
            )
            unresolved = cur.fetchone()[0]
            if unresolved:
                print(
                    f"WARNING: {unresolved} row(s) with a predicted RUL have no "
                    "predicted_rul_unit; manual review advised."
                )
            else:
                print("All rows with a predicted RUL have a resolved unit.")
    finally:
        conn.close()
    print("Migration complete. No rows deleted; existing values preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
