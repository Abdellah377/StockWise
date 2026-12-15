"""Validate and copy a StockWise SQLite database into an empty MySQL schema.

Run from the backend directory. The source is always opened read-only. A real
import requires both --execute and --confirm-target matching the database name
in DATABASE_URL. Existing target rows are never updated, replaced, or deleted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, UniqueConstraint, and_, create_engine, func, inspect, select
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlalchemy.engine import Connection, Engine, make_url

import app.models  # noqa: F401
from app.database import Base, database_engine_options


class MigrationError(RuntimeError):
    pass


def enforce_source_hash(report: dict, expected_hash: str | None, execute: bool) -> None:
    if execute and not expected_hash:
        raise MigrationError("--execute requires --expected-source-sha256.")
    if not expected_hash:
        return
    normalized = expected_hash.strip().lower()
    if len(normalized) != 64 or any(character not in "0123456789abcdef" for character in normalized):
        raise MigrationError("--expected-source-sha256 must be a 64-character SHA-256 value.")
    if report["source_sha256"].lower() != normalized:
        raise MigrationError(
            "Source SHA-256 does not match the approved database. No import was attempted."
        )
    report["expected_source_sha256"] = normalized
    report["source_hash_verified"] = True


def application_tables():
    return list(Base.metadata.sorted_tables)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_source_read_only(source_path: Path) -> sqlite3.Connection:
    resolved = source_path.expanduser().resolve(strict=True)
    connection = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def _quoted(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _coerce_source_value(column, value):
    if value is None:
        return None
    if isinstance(column.type, DateTime):
        return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if isinstance(column.type, Boolean):
        return bool(value)
    if isinstance(column.type, Integer):
        return int(value)
    if isinstance(column.type, Float):
        return float(value)
    return value


def _expected_sqlite_type(column) -> str:
    return str(column.type.compile(dialect=sqlite_dialect.dialect())).upper()


def load_and_validate_source(source_path: Path) -> tuple[dict[str, list[dict]], dict]:
    with open_source_read_only(source_path) as source:
        integrity = [row[0] for row in source.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise MigrationError(f"SQLite integrity check failed: {integrity[:5]}")
        foreign_key_violations = list(source.execute("PRAGMA foreign_key_check"))
        if foreign_key_violations:
            raise MigrationError(
                f"SQLite foreign-key check found {len(foreign_key_violations)} violation(s)."
            )

        available = {
            row[0]
            for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        expected_names = {table.name for table in application_tables()}
        missing = sorted(expected_names - available)
        if missing:
            raise MigrationError(f"Source database is missing tables: {', '.join(missing)}")

        rows_by_table: dict[str, list[dict]] = {}
        counts: dict[str, int] = {}
        for table in application_tables():
            info = list(source.execute(f"PRAGMA table_info({_quoted(table.name)})"))
            actual_columns = [row[1] for row in info]
            expected_columns = [column.name for column in table.columns]
            if actual_columns != expected_columns:
                raise MigrationError(
                    f"Column mismatch for {table.name}: expected {expected_columns}, got {actual_columns}."
                )
            for column, column_info in zip(table.columns, info):
                actual_type = str(column_info[2]).upper()
                expected_type = _expected_sqlite_type(column)
                actual_nullable = not bool(column_info[3]) and not bool(column_info[5])
                expected_nullable = bool(column.nullable)
                if actual_type != expected_type or actual_nullable != expected_nullable:
                    raise MigrationError(
                        f"Schema mismatch for {table.name}.{column.name}: "
                        f"expected {expected_type} nullable={expected_nullable}, "
                        f"got {actual_type} nullable={actual_nullable}."
                    )

            columns_sql = ", ".join(_quoted(column.name) for column in table.columns)
            order_sql = " ORDER BY " + ", ".join(
                _quoted(column.name) for column in table.primary_key.columns
            )
            source_rows = source.execute(
                f"SELECT {columns_sql} FROM {_quoted(table.name)}{order_sql}"
            )
            converted = [
                {
                    column.name: _coerce_source_value(column, row[column.name])
                    for column in table.columns
                }
                for row in source_rows
            ]
            rows_by_table[table.name] = converted
            counts[table.name] = len(converted)

    report = {
        "source": str(source_path.expanduser().resolve()),
        "source_sha256": file_sha256(source_path.expanduser().resolve()),
        "source_counts": counts,
        "source_total_rows": sum(counts.values()),
        "source_integrity": "ok",
        "source_foreign_key_violations": 0,
    }
    report["source_business_consistency"] = business_consistency(rows_by_table)
    validate_financial_consistency(report["source_business_consistency"])
    return rows_by_table, report


def _canonical_value(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="microseconds")
    if isinstance(value, float):
        return value.hex()
    return value


def _canonical_row(table, row: dict) -> tuple:
    return tuple(_canonical_value(row[column.name]) for column in table.columns)


def business_consistency(rows_by_table: dict[str, list[dict]]) -> dict:
    sales = rows_by_table.get("ventes", [])
    sale_details = rows_by_table.get("details_ventes", [])
    detail_totals: dict[int, list[float]] = {}
    line_total_mismatches: list[int] = []
    for detail in sale_details:
        detail_totals.setdefault(detail["sale_id"], []).append(float(detail["total_amount"]))
        calculated = float(detail["quantity_sold"]) * float(detail["unit_price"])
        if not math.isclose(float(detail["total_amount"]), calculated, rel_tol=0, abs_tol=1e-9):
            line_total_mismatches.append(detail["id"])

    header_detail_mismatches: list[int] = []
    for sale in sales:
        detail_total = math.fsum(detail_totals.get(sale["id"], []))
        if not math.isclose(float(sale["total_amount"] or 0), detail_total, rel_tol=0, abs_tol=1e-9):
            header_detail_mismatches.append(sale["id"])

    lot_totals: dict[int, list[float]] = {}
    lot_status_counts: dict[str, int] = {}
    for lot in rows_by_table.get("lots", []):
        lot_totals.setdefault(lot["ingredient_id"], []).append(float(lot["quantity"] or 0))
        status = str(lot["status"])
        lot_status_counts[status] = lot_status_counts.get(status, 0) + 1
    stock_lot_differences = {
        stock["ingredient_id"]: float(stock["quantity"])
        - math.fsum(lot_totals.get(stock["ingredient_id"], []))
        for stock in rows_by_table.get("stocks", [])
    }
    discrepancy_ids = [
        ingredient_id
        for ingredient_id, difference in stock_lot_differences.items()
        if not math.isclose(difference, 0, rel_tol=0, abs_tol=1e-9)
    ]

    def total(table: str, column: str) -> float:
        return math.fsum(
            float(row[column])
            for row in rows_by_table.get(table, [])
            if row[column] is not None
        )

    summary = {
        "sales_header_total": total("ventes", "total_amount"),
        "sales_detail_total": total("details_ventes", "total_amount"),
        "sales_quantity_total": total("details_ventes", "quantity_sold"),
        "stock_quantity_total": total("stocks", "quantity"),
        "lot_quantity_total": total("lots", "quantity"),
        "stock_lot_difference_total": math.fsum(stock_lot_differences.values()),
        "stock_lot_discrepancy_count": len(discrepancy_ids),
        "stock_lot_discrepancy_ingredient_ids": discrepancy_ids,
        "lot_status_counts": dict(sorted(lot_status_counts.items())),
        "sale_header_detail_mismatch_count": len(header_detail_mismatches),
        "sale_header_detail_mismatch_ids": header_detail_mismatches[:50],
        "sale_line_total_mismatch_count": len(line_total_mismatches),
        "sale_line_total_mismatch_ids": line_total_mismatches[:50],
        "negative_quantity_counts": {
            table: sum(
                float(row["quantity"]) < 0 for row in rows_by_table.get(table, [])
            )
            for table in ("stocks", "lots", "mouvements_stock")
        },
    }
    return summary


def validate_financial_consistency(summary: dict) -> None:
    if summary["sale_header_detail_mismatch_count"]:
        raise MigrationError("Sale header totals do not match their detail totals.")
    if summary["sale_line_total_mismatch_count"]:
        raise MigrationError("Sale detail totals do not match quantity multiplied by unit price.")
    if not math.isclose(
        summary["sales_header_total"],
        summary["sales_detail_total"],
        rel_tol=0,
        abs_tol=1e-9,
    ):
        raise MigrationError("Overall sale header and detail totals do not match.")


def _unique_column_groups(table) -> list[tuple]:
    groups = []
    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            groups.append(tuple(constraint.columns))
    for index in table.indexes:
        if index.unique:
            groups.append(tuple(index.columns))
    return groups


def _target_counts(connection: Connection) -> dict[str, int]:
    return {
        table.name: int(connection.execute(select(func.count()).select_from(table)).scalar_one())
        for table in application_tables()
    }


def validate_target_schema(connection: Connection) -> None:
    available = set(inspect(connection).get_table_names())
    missing = sorted({table.name for table in application_tables()} - available)
    if missing:
        raise MigrationError(
            "Target schema is incomplete. Run 'alembic upgrade head' first. Missing: "
            + ", ".join(missing)
        )


def detect_target_conflicts(connection: Connection, rows_by_table: dict[str, list[dict]]) -> dict:
    counts = _target_counts(connection)
    duplicates: list[dict] = []
    conflicts: list[dict] = []
    for table in application_tables():
        primary_key = tuple(table.primary_key.columns)
        unique_groups = _unique_column_groups(table)
        for source_row in rows_by_table[table.name]:
            pk_filter = and_(*(column == source_row[column.name] for column in primary_key))
            existing = connection.execute(select(table).where(pk_filter)).mappings().first()
            if existing is not None:
                item = {column.name: source_row[column.name] for column in primary_key}
                if _canonical_row(table, dict(existing)) == _canonical_row(table, source_row):
                    duplicates.append({"table": table.name, "primary_key": item})
                else:
                    conflicts.append({"table": table.name, "primary_key": item, "reason": "primary key"})
                continue
            for unique_columns in unique_groups:
                if any(source_row[column.name] is None for column in unique_columns):
                    continue
                unique_filter = and_(*(
                    column == source_row[column.name] for column in unique_columns
                ))
                unique_match = connection.execute(
                    select(table).where(unique_filter)
                ).mappings().first()
                if unique_match is not None:
                    conflicts.append(
                        {
                            "table": table.name,
                            "columns": [column.name for column in unique_columns],
                            "reason": "unique value",
                        }
                    )
                    break
    return {
        "target_counts_before": counts,
        "duplicate_rows": duplicates[:50],
        "duplicate_row_count": len(duplicates),
        "conflicting_rows": conflicts[:50],
        "conflicting_row_count": len(conflicts),
        "target_is_empty": not any(counts.values()),
    }


def preflight_target(engine: Engine, rows_by_table: dict[str, list[dict]]) -> dict:
    try:
        with engine.connect() as connection:
            validate_target_schema(connection)
            return detect_target_conflicts(connection, rows_by_table)
    except MigrationError:
        raise
    except Exception as exc:
        raise MigrationError("Could not connect to or inspect the target database.") from exc


def _validate_target_rows(connection: Connection, rows_by_table: dict[str, list[dict]]) -> dict:
    counts = _target_counts(connection)
    actual_rows_by_table: dict[str, list[dict]] = {}
    for table in application_tables():
        expected = rows_by_table[table.name]
        if counts[table.name] != len(expected):
            raise MigrationError(
                f"Row-count mismatch for {table.name}: expected {len(expected)}, got {counts[table.name]}."
            )
        primary_key = tuple(table.primary_key.columns)
        actual = connection.execute(select(table).order_by(*primary_key)).mappings().all()
        actual_rows_by_table[table.name] = [dict(row) for row in actual]
        if [_canonical_row(table, row) for row in actual_rows_by_table[table.name]] != [
            _canonical_row(table, row) for row in expected
        ]:
            raise MigrationError(f"Value validation failed for {table.name}.")

    orphan_counts = {}
    for table in application_tables():
        for foreign_key in table.foreign_keys:
            child = foreign_key.parent
            parent = foreign_key.column
            query = (
                select(func.count())
                .select_from(table.outerjoin(parent.table, child == parent))
                .where(child.is_not(None), parent.is_(None))
            )
            count = int(connection.execute(query).scalar_one())
            key = f"{table.name}.{child.name}->{parent.table.name}.{parent.name}"
            orphan_counts[key] = count
            if count:
                raise MigrationError(f"Referential-integrity validation failed for {key}: {count} orphan(s).")
    target_business_consistency = business_consistency(actual_rows_by_table)
    validate_financial_consistency(target_business_consistency)
    source_business_consistency = business_consistency(rows_by_table)
    if target_business_consistency != source_business_consistency:
        raise MigrationError("Target business-consistency totals do not match the source.")
    return {
        "target_counts_after": counts,
        "target_total_rows": sum(counts.values()),
        "orphan_counts": orphan_counts,
        "target_business_consistency": target_business_consistency,
    }


def import_rows(engine: Engine, rows_by_table: dict[str, list[dict]]) -> dict:
    with engine.begin() as connection:
        validate_target_schema(connection)
        counts_before = _target_counts(connection)
        if any(counts_before.values()):
            raise MigrationError(
                "Target application tables are not empty. No rows were inserted or overwritten."
            )
        for table in application_tables():
            rows = rows_by_table[table.name]
            for offset in range(0, len(rows), 500):
                connection.execute(table.insert(), rows[offset : offset + 500])
        return _validate_target_rows(connection, rows_by_table)


def _target_engine(target_url: str) -> Engine:
    return create_engine(target_url, **database_engine_options(target_url))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sqlite", required=True, type=Path)
    parser.add_argument("--target-database", required=True)
    parser.add_argument(
        "--expected-source-sha256",
        help="Approved SHA-256 of the source; required with --execute.",
    )
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--confirm-target",
        help="Required with --execute; must exactly match --target-database.",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    target_url = os.environ.get("DATABASE_URL", "").strip()
    if not target_url:
        print("DATABASE_URL is required for the target MySQL database.", file=sys.stderr)
        return 2
    parsed_url = make_url(target_url)
    if parsed_url.get_backend_name() != "mysql":
        print("DATABASE_URL must use the MySQL dialect for this utility.", file=sys.stderr)
        return 2
    if parsed_url.database != args.target_database:
        print("--target-database does not match the database selected by DATABASE_URL.", file=sys.stderr)
        return 2
    if args.execute and args.confirm_target != args.target_database:
        print("--execute requires --confirm-target to exactly match --target-database.", file=sys.stderr)
        return 2

    try:
        rows_by_table, report = load_and_validate_source(args.source_sqlite)
        enforce_source_hash(report, args.expected_source_sha256, args.execute)
        engine = _target_engine(target_url)
        try:
            report.update(preflight_target(engine, rows_by_table))
            report["target_database"] = args.target_database
            report["mode"] = "execute" if args.execute else "dry-run"
            if report["conflicting_row_count"] or not report["target_is_empty"]:
                raise MigrationError(
                    "Target application tables are not empty or contain conflicts. No import is allowed."
                )
            if args.execute:
                report.update(import_rows(engine, rows_by_table))
                report["status"] = "imported-and-validated"
            else:
                report["status"] = "validated-no-changes"
            print(json.dumps(report, indent=2, sort_keys=True, default=str))
        finally:
            engine.dispose()
    except (MigrationError, FileNotFoundError) as exc:
        print(f"Migration blocked: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
