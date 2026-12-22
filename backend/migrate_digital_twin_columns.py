"""Additive PostgreSQL migration: generalized Digital Twin metadata.

Prepares ``digital_twin_states`` for Tire, Engine Oil and Battery while
preserving all existing Brake Pad rows and values.

Adds nullable metadata columns:
- component_type, health_confidence
- degradation_available, degradation_metric, degradation_unit,
  degradation_basis
- health_context, telemetry_snapshot, data_provenance

Relaxes ``health_score`` and ``degradation_rate`` to NULL so an honest
INSUFFICIENT_DATA state (and an unavailable degradation trend) can be stored
without fabricating a zero. Existing numeric values are never rewritten.

Backfill policy:
- ``component_type`` is copied from ``components.component_type`` only through
  the reliable ``component_id`` join, and only where it is currently NULL.
- Rows whose ``component_id`` does not resolve to exactly one component are
  detected using only pre-existing columns. The migration refuses to modify
  the schema while any such rows exist; ``--allow-unresolved-components`` is an
  explicit safe override that leaves them NULL for manual review without ever
  guessing a component type.
- Legacy Brake Pad degradation metadata is described (unit ``mm/km``, basis
  ``legacy_brake_formula``) without changing ``degradation_rate``.
- No health or degradation value is ever invented.

Safety requirements (mirrors the existing telemetry migrations):
- Requires a non-empty, readable PostgreSQL dump file via ``--backup-dump``.
- ``SMARTFLEET_BACKUP_ATTESTED=1`` is honored only with
  ``--i-confirm-backup-exists`` as a manual operator attestation.
- Idempotent: ``ADD COLUMN IF NOT EXISTS``, ``DROP NOT NULL``, and NULL-guarded
  backfills make reruns no-ops.
- ``--check-only`` inspects and reports without any writes.
- ``--schema`` selects an isolated schema for tests; never run DDL against the
  development database or ``public`` without explicit approval.

Rollback limitation: restoring ``NOT NULL`` on ``health_score`` /
``degradation_rate`` is impossible once honest NULL states exist without
deleting rows or fabricating values. Keep the pre-migration dump.

Usage (dev only, with explicit approval):
    venv/bin/python backend/migrate_digital_twin_columns.py --dsn "$DATABASE_URL" \\
        --backup-dump /path/to/pre_migration.dump
"""

from __future__ import annotations

import argparse
import os
import sys


NEW_COLUMNS = (
    ("component_type", "VARCHAR(64)"),
    ("health_confidence", "VARCHAR(16)"),
    ("degradation_available", "BOOLEAN"),
    ("degradation_metric", "VARCHAR(64)"),
    ("degradation_unit", "VARCHAR(32)"),
    ("degradation_basis", "VARCHAR(128)"),
    ("health_context", "TEXT"),
    ("telemetry_snapshot", "TEXT"),
    ("data_provenance", "VARCHAR(64)"),
)

NULLABLE_COLUMNS = ("health_score", "degradation_rate")

TABLE = "digital_twin_states"
COMPONENTS = "components"

INDEX_NAME = "ix_digital_twin_lookup"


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
        help="Database schema containing the tables (default: public). "
        "Integration tests use an isolated schema.",
    )
    parser.add_argument(
        "--allow-unresolved-components",
        action="store_true",
        help="Explicit safe override: proceed when historical rows reference a "
        "component_id that does not resolve to exactly one component. Such rows "
        "are never assigned a component_type; they are left NULL for manual "
        "review. Without this flag the migration refuses to modify the schema.",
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
            # --- Inspect dialect / table / columns before modifying anything.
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

            # Orphan / unresolved component associations cannot be safely
            # backfilled and must not be guessed. This inspection deliberately
            # uses only columns that already exist on the original schema
            # (``component_id`` and the ``components`` table); it never
            # references ``component_type`` before the DDL below creates it.
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T} dt
                LEFT JOIN {C} c ON dt.component_id = c.id
                WHERE c.id IS NULL;
                """
            )
            orphan_count = cur.fetchone()[0]
            print(f"Rows with unresolved component association: {orphan_count}")

            cur.execute(
                f"""
                SELECT DISTINCT dt.component_id FROM {T} dt
                LEFT JOIN {C} c ON dt.component_id = c.id
                WHERE c.id IS NULL
                ORDER BY dt.component_id
                LIMIT 50;
                """
            )
            orphan_ids = [row[0] for row in cur.fetchall()]
            if orphan_ids:
                print(f"Unresolved component_id values (up to 50): {orphan_ids}")

            cur.execute(
                f"""
                SELECT c.component_type, COUNT(*)
                FROM {T} dt JOIN {C} c ON dt.component_id = c.id
                GROUP BY c.component_type ORDER BY 1;
                """
            )
            print(f"Rows by component type (before): {cur.fetchall()}")

        if orphan_count and not args.allow_unresolved_components:
            print(
                "REFUSING to modify schema: "
                f"{orphan_count} historical row(s) reference an unresolved "
                "component association. No component_type is ever guessed. "
                "Review the listed component_id value(s), repair the historical "
                "association, or re-run with --allow-unresolved-components to "
                "leave them NULL.",
                file=sys.stderr,
            )
            return 2
        if orphan_count:
            print(
                "WARNING: --allow-unresolved-components set; "
                f"{orphan_count} unresolved row(s) will keep component_type NULL."
            )

        if args.check_only:
            print("Check-only mode: no DDL or backfill executed.")
            return 0

        # --- Additive, idempotent DDL: one statement per column.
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
            cur.execute(
                f"""
                CREATE INDEX IF NOT EXISTS {INDEX_NAME}
                ON {T} (vehicle_id, component_id, last_updated DESC);
                """
            )
            print(f"Index ensured: {INDEX_NAME}.")

        # --- Backfill component_type only through the reliable join.
        with conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE {T} dt SET component_type = c.component_type
                FROM {C} c
                WHERE dt.component_id = c.id
                  AND dt.component_type IS NULL
                  AND c.component_type IS NOT NULL;
                """
            )
            print(f"Backfilled component_type: {cur.rowcount} rows.")

        # --- Describe legacy Brake degradation metadata without changing values.
        with conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE {T}
                SET degradation_available = TRUE,
                    degradation_metric = 'thickness',
                    degradation_unit = 'mm/km',
                    degradation_basis = 'legacy_brake_formula'
                WHERE component_type = 'Brake Pad'
                  AND degradation_available IS NULL
                  AND degradation_rate IS NOT NULL;
                """
            )
            print(
                "Backfilled legacy Brake degradation metadata: "
                f"{cur.rowcount} rows (numeric values unchanged)."
            )

        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT c.component_type, COUNT(*)
                FROM {T} dt JOIN {C} c ON dt.component_id = c.id
                GROUP BY c.component_type ORDER BY 1;
                """
            )
            print(f"Rows by component type (after): {cur.fetchall()}")
            cur.execute(
                f"""
                SELECT COUNT(*) FROM {T}
                WHERE component_type IS NULL
                  AND (health_score IS NOT NULL OR degradation_rate IS NOT NULL);
                """
            )
            unresolved = cur.fetchone()[0]
            if unresolved:
                print(
                    f"WARNING: {unresolved} populated row(s) still have a NULL "
                    "component_type; manual review advised."
                )
            else:
                print("All populated rows have a resolved component_type.")
    finally:
        conn.close()
    print("Migration complete. No rows deleted; existing values preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
