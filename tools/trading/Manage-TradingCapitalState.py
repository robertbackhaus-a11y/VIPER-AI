# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Controlled management CLI for auditable portfolio capital-state records.

With per-portfolio cash (``Migrate-TradingPortfolioCash.py``) ``set`` records the state of one portfolio (``--portfolio-id``, default 1 = "Main") and
``show`` resolves one portfolio or, without ``--portfolio-id``, the total of all active portfolios.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import date
from pathlib import Path
import runtime_paths  # sibling module: the runtime root (VIPER_TRADING_ROOT) and its default paths
from typing import Optional

import portfolio_scope
from capital_state import (
    EXTERNAL_FUNDING_KEY,
    FEATURE_VERSION,
    FEATURE_VERSION_KEY,
    TABLE_NAME,
    read_external_funding_available,
    resolve_capital_state,
)
from strategy_config import CapitalStateConfig


DB_PATH = runtime_paths.default_db_path()
ALLOWED_QUALITIES = {"available", "partial", "unavailable", "stale"}


class CapitalStateValidationError(ValueError):
    """Raised for an invalid or unsafe capital-state request."""


class CapitalStateSchemaError(RuntimeError):
    """Raised until the explicit capital-state migration is applied."""


def _iso_date(value: str, field_name: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as exc:
        raise CapitalStateValidationError(
            f"{field_name} must be an ISO date (YYYY-MM-DD)"
        ) from exc


def _connect(db_path: Path, *, write: bool) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"Trading DB not found: {db_path}")
    if write:
        conn = sqlite3.connect(str(db_path), timeout=10.0, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
    else:
        conn = sqlite3.connect(
            f"file:///{db_path.as_posix()}?mode=ro", uri=True, timeout=10.0
        )
        conn.execute("PRAGMA query_only = ON")
    conn.row_factory = sqlite3.Row
    return conn


def _require_feature(conn: sqlite3.Connection) -> None:
    table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (TABLE_NAME,)
    ).fetchone()
    if table is None:
        raise CapitalStateSchemaError(
            "portfolio_capital_state table is missing; apply "
            "Migrate-TradingCapitalState.py --write first"
        )
    marker = conn.execute(
        "SELECT value FROM metadata WHERE key = ?", (FEATURE_VERSION_KEY,)
    ).fetchone()
    if marker is None or marker["value"] != FEATURE_VERSION:
        raise CapitalStateSchemaError(
            f"metadata.{FEATURE_VERSION_KEY} must equal {FEATURE_VERSION}"
        )


def _validate_new_state(
    *,
    as_of: str,
    currency: str,
    cash_available: Optional[float],
    buying_power: Optional[float],
    source: str,
    quality: str,
) -> dict:
    normalized_currency = str(currency or "").strip().upper()
    if normalized_currency != "EUR":
        raise CapitalStateValidationError("currency must be EUR for the current portfolio")
    normalized_source = str(source or "").strip()
    if not normalized_source:
        raise CapitalStateValidationError("source must not be empty")
    if quality not in ALLOWED_QUALITIES:
        raise CapitalStateValidationError(f"invalid quality: {quality}")
    return {
        "as_of": _iso_date(as_of, "as_of"),
        "base_currency": normalized_currency,
        "cash_available": float(cash_available) if cash_available is not None else None,
        "buying_power": float(buying_power) if buying_power is not None else None,
        "source": normalized_source,
        "quality": quality,
    }


def _require_portfolio(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> Optional[int]:
    """``portfolio_id`` checked against the database; without per-portfolio cash none can be named: the state is global."""
    if portfolio_id is None:
        return None
    if not portfolio_scope.cash_available(conn):
        raise CapitalStateValidationError(
            "the capital state is global; apply Migrate-TradingPortfolioCash.py --write before using --portfolio-id"
        )
    try:
        return portfolio_scope.require_portfolio(conn, portfolio_id)
    except ValueError as exc:
        raise CapitalStateValidationError(str(exc)) from exc


def _payload(row: sqlite3.Row | dict) -> dict:
    return {
        "id": row["id"],
        **({"portfolio_id": row["portfolio_id"]} if "portfolio_id" in row.keys() else {}),
        "as_of": row["as_of"],
        "base_currency": row["base_currency"],
        "cash_available": row["cash_available"],
        "buying_power": row["buying_power"],
        "source": row["source"],
        "quality": row["quality"],
        "notes": row["notes"],
        "created_at": row["created_at"],
    }


def set_capital_state(
    conn: sqlite3.Connection,
    *,
    as_of: str,
    currency: str,
    cash_available: Optional[float],
    buying_power: Optional[float],
    source: str,
    quality: str = "available",
    notes: Optional[str] = None,
    portfolio_id: Optional[int] = None,
    write: bool = False,
) -> dict:
    """Record one state; with per-portfolio cash it belongs to ``portfolio_id`` (default: the default portfolio "Main")."""
    _require_feature(conn)
    if portfolio_scope.cash_available(conn) and portfolio_id is None:
        portfolio_id = portfolio_scope.DEFAULT_PORTFOLIO_ID
    portfolio_id = _require_portfolio(conn, portfolio_id)
    payload = _validate_new_state(
        as_of=as_of,
        currency=currency,
        cash_available=cash_available,
        buying_power=buying_power,
        source=source,
        quality=quality,
    )
    payload["notes"] = notes
    if portfolio_id is not None:
        payload["portfolio_id"] = portfolio_id
    if not write:
        return {"dry_run": True, "would_insert": payload}

    conn.execute("BEGIN IMMEDIATE")
    try:
        columns = ("as_of", "base_currency", "cash_available", "buying_power", "source", "quality", "notes") + (
            ("portfolio_id",) if portfolio_id is not None else ()
        )
        cursor = conn.execute(
            f"INSERT INTO portfolio_capital_state({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
            tuple(payload[column] for column in columns),
        )
        row = conn.execute(
            "SELECT * FROM portfolio_capital_state WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"dry_run": False, "inserted": _payload(row)}


def record_cash(
    conn: sqlite3.Connection,
    *,
    as_of: str,
    portfolio_id: int,
    cash_available: Optional[float] = None,
    buying_power: Optional[float] = None,
    change: Optional[float] = None,
    notes: Optional[str] = None,
    write: bool = False,
) -> dict:
    """The cash of one portfolio at ``as_of``: a new balance (``cash_available``) or a deposit / withdrawal (``change`` > 0 / < 0) on the latest state
    at or before ``as_of``.  Either way one new state is recorded with :func:`set_capital_state` -- a balance, never a transaction.

    Refused when the portfolio already has a younger state (the new one would not be the current one and the cash would look unchanged), when a
    change finds no state to start from, and when a withdrawal exceeds the cash."""
    _require_feature(conn)
    if not portfolio_scope.cash_available(conn):
        raise CapitalStateValidationError("the capital state is global; apply Migrate-TradingPortfolioCash.py --write first")
    portfolio_id = _require_portfolio(conn, portfolio_id)
    day = _iso_date(as_of, "as_of")
    younger = conn.execute("SELECT MAX(as_of) FROM portfolio_capital_state WHERE portfolio_id = ? AND as_of > ?", (portfolio_id, day)).fetchone()[0]
    if younger:
        raise CapitalStateValidationError(f"Es gibt bereits einen jüngeren Cash-Stand vom {str(younger)[:10]}: der neue Stand muss mindestens von diesem Tag sein")
    before = resolve_capital_state(conn, day, portfolio_id=portfolio_id)
    if change is not None:
        if cash_available is not None:
            raise CapitalStateValidationError("Entweder einen neuen Cash-Stand oder eine Ein-/Auszahlung angeben, nicht beides")
        if not change:
            raise CapitalStateValidationError("Der Betrag der Ein-/Auszahlung muss größer als 0 sein")
        if before.cash_available is None:
            raise CapitalStateValidationError("Für das Depot ist noch kein Cash-Stand erfasst: zuerst den Cash-Bestand setzen")
        cash_available = round(before.cash_available + change, 2)
        if cash_available < 0:
            raise CapitalStateValidationError(f"Die Auszahlung übersteigt den Cash von {before.cash_available:.2f} EUR")
        buying_power = round(before.buying_power + change, 2) if before.buying_power is not None else None
        source = "Einzahlung" if change > 0 else "Auszahlung"
    else:
        if cash_available is None:
            raise CapitalStateValidationError("Cash-Stand fehlt")
        if cash_available < 0:
            raise CapitalStateValidationError("Der Cash-Stand darf nicht negativ sein")
        source = "manuell"
    result = set_capital_state(conn, as_of=day, currency="EUR", cash_available=cash_available, buying_power=buying_power, source=source,
                               notes=notes, portfolio_id=portfolio_id, write=write)
    return {**result, "portfolio_id": portfolio_id, "as_of": day, "change": change,
            "before": {"cash_available": before.cash_available, "buying_power": before.buying_power, "as_of": before.as_of},
            "after": {"cash_available": cash_available, "buying_power": buying_power, "as_of": day}}


def show_capital_state(
    conn: sqlite3.Connection,
    *,
    evaluation_as_of: str,
    freshness_max_age_days: Optional[int] = None,
    portfolio_id: Optional[int] = None,
) -> dict:
    """The resolved state of one portfolio, or with ``portfolio_id`` None the total of all active portfolios."""
    _require_feature(conn)
    portfolio_id = _require_portfolio(conn, portfolio_id)
    evaluation = _iso_date(evaluation_as_of, "as_of")
    if freshness_max_age_days is not None and freshness_max_age_days < 0:
        raise CapitalStateValidationError("freshness_max_age_days must be non-negative")
    resolved = resolve_capital_state(
        conn,
        evaluation,
        CapitalStateConfig(freshness_max_age_days=freshness_max_age_days),
        portfolio_id=portfolio_id,
    )
    return {
        "evaluation_as_of": evaluation,
        "portfolio": portfolio_scope.label(conn, portfolio_id),
        "cash_available": resolved.cash_available,
        "cash_quality": resolved.cash_quality.status.value,
        "cash_quality_details": resolved.cash_quality.details,
        "buying_power": resolved.buying_power,
        "buying_power_quality": resolved.buying_power_quality.status.value,
        "buying_power_quality_details": resolved.buying_power_quality.details,
        "capital_state_as_of": resolved.as_of,
        "capital_state_source": resolved.source,
    }


def external_funding(conn: sqlite3.Connection, *, available: Optional[bool] = None, write: bool = False) -> dict:
    """Show (``available`` is None) or set the standing flag ``metadata.external_funding_available``.

    The flag is a planning capability for the Portfolio Action Planner, not a booking: no cash transaction, no capital-state row and no
    order is created.  Without ``--write`` a change is only previewed.  A missing key means false.
    """

    current = read_external_funding_available(conn)
    if available is None:
        return {"external_funding_available": current, "key": f"metadata.{EXTERNAL_FUNDING_KEY}"}
    value = "true" if available else "false"
    if not write:
        return {"dry_run": True, "key": f"metadata.{EXTERNAL_FUNDING_KEY}", "current": current, "would_set": available}
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            "INSERT INTO metadata(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
            (EXTERNAL_FUNDING_KEY, value),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"dry_run": False, "key": f"metadata.{EXTERNAL_FUNDING_KEY}", "previous": current, "external_funding_available": available}


def validate_capital_states(conn: sqlite3.Connection) -> list[str]:
    try:
        _require_feature(conn)
    except CapitalStateSchemaError as exc:
        return [str(exc)]
    errors: list[str] = []
    rows = conn.execute("SELECT * FROM portfolio_capital_state ORDER BY id").fetchall()
    for row in rows:
        try:
            _iso_date(row["as_of"], "as_of")
        except CapitalStateValidationError as exc:
            errors.append(f"capital state id={row['id']}: {exc}")
        if row["base_currency"] != "EUR":
            errors.append(f"capital state id={row['id']} has non-EUR base_currency")
        if not str(row["source"] or "").strip():
            errors.append(f"capital state id={row['id']} has an empty source")
        if row["quality"] not in ALLOWED_QUALITIES:
            errors.append(f"capital state id={row['id']} has invalid quality={row['quality']}")
    if portfolio_scope.cash_available(conn):
        for row in conn.execute(
            "SELECT s.id, s.portfolio_id FROM portfolio_capital_state s LEFT JOIN portfolio p ON p.id = s.portfolio_id WHERE p.id IS NULL"
        ):
            errors.append(f"capital state id={row['id']} belongs to the unknown portfolio {row['portfolio_id']}")
    return errors


def _print(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Manage auditable portfolio capital state")
    parser.add_argument("--db-path", "--db", dest="db_path", type=Path, default=DB_PATH, help="override trading DB path")
    subparsers = parser.add_subparsers(dest="command", required=True)

    show_parser = subparsers.add_parser("show", help="resolve capital state at an evaluation date")
    show_parser.add_argument("--db-path", "--db", dest="command_db_path", type=Path, help=argparse.SUPPRESS)
    show_parser.add_argument("--as-of", default=date.today().isoformat())
    show_parser.add_argument("--freshness-max-age-days", type=int)
    show_parser.add_argument("--portfolio-id", type=int, help="one portfolio (depot); omit for the total of all active portfolios")

    set_parser = subparsers.add_parser("set", help="record one capital state (dry-run by default)")
    set_parser.add_argument("--db-path", "--db", dest="command_db_path", type=Path, help=argparse.SUPPRESS)
    set_parser.add_argument("--as-of", required=True)
    set_parser.add_argument("--currency", required=True)
    set_parser.add_argument("--cash-available", type=float)
    set_parser.add_argument("--buying-power", type=float)
    set_parser.add_argument("--source", required=True)
    set_parser.add_argument("--quality", choices=sorted(ALLOWED_QUALITIES), default="available")
    set_parser.add_argument("--notes")
    set_parser.add_argument("--portfolio-id", type=int, help="the portfolio (depot) of the state; default 1 (Main)")
    set_parser.add_argument("--write", action="store_true")

    funding_parser = subparsers.add_parser("external-funding", help="show or set the external-funding planning flag (dry-run by default)")
    funding_parser.add_argument("--db-path", "--db", dest="command_db_path", type=Path, help=argparse.SUPPRESS)
    funding_parser.add_argument("--available", choices=("true", "false"), help="omit to show the current value")
    funding_parser.add_argument("--write", action="store_true")

    validate_parser = subparsers.add_parser("validate", help="validate capital-state records")
    validate_parser.add_argument("--db-path", "--db", dest="command_db_path", type=Path, help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    write = bool(getattr(args, "write", False))
    db_path = getattr(args, "command_db_path", None) or args.db_path
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = _connect(db_path, write=write)
        if args.command == "show":
            _print(show_capital_state(
                conn,
                evaluation_as_of=args.as_of,
                freshness_max_age_days=args.freshness_max_age_days,
                portfolio_id=args.portfolio_id,
            ))
            return 0
        if args.command == "external-funding":
            _print(external_funding(conn, available=None if args.available is None else args.available == "true", write=write))
            return 0
        if args.command == "set":
            _print(set_capital_state(
                conn,
                as_of=args.as_of,
                currency=args.currency,
                cash_available=args.cash_available,
                buying_power=args.buying_power,
                source=args.source,
                quality=args.quality,
                notes=args.notes,
                portfolio_id=args.portfolio_id,
                write=write,
            ))
            return 0
        errors = validate_capital_states(conn)
        _print({"ok": not errors, "errors": errors})
        return 0 if not errors else 1
    except (CapitalStateSchemaError, CapitalStateValidationError, FileNotFoundError) as exc:
        _print({"ok": False, "error": str(exc)})
        return 2
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
