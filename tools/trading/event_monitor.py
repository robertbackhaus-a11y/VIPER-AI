# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM04: which stored news / SEC events belong to which position, watchlist candidate and investment thesis.

No new source, no new table, no second dedup rule.  The window of stored ``news`` and ``events`` rows is read by
:func:`market_intelligence.load_db_context` (which also builds the alias index and the position / watchlist membership),
the rows are normalised by :func:`market_intelligence.news_events` / :func:`sec_events` and folded to one entry per real-world
message by :func:`market_intelligence.merge_duplicates` - the same deterministic rules the market-intelligence report uses.
On top of that this module answers only the mapping question:

* which securities are affected (``security_aliases.AliasIndex`` resolution, structured ``security_id`` first);
* what role each affected security has - ``position`` (shares > 0), ``watchlist`` candidate, ``thesis`` (a finished
  ``analysis_case`` of that security, see ``analysis_store.list_cases``);
* which cases a caller can open to re-evaluate the thesis (IM05 decides on that trigger, not this module).

Events whose security cannot be resolved are reported as ``unassigned`` instead of being dropped: a message without a
target security is a fact about the data, not something to hide.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

import analysis_store
import market_intelligence
import runtime_paths
import viper_reasoning
from security_aliases import AliasIndex

ROLES = ("position", "watchlist", "thesis")
FINISHED = ("DONE", "INSUFFICIENT_DATA")


def _window(since: Optional[str], until: Optional[str]) -> tuple[str, str]:
    """ISO date window; the default is the last 90 days up to today."""
    end = until or date.today().isoformat()
    start = since or (date.today() - timedelta(days=90)).isoformat()
    return str(start), str(end)


def _security_names(conn: sqlite3.Connection) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for row in conn.execute("SELECT id, symbol, name FROM security"):
        out[int(row["id"])] = {"security_id": int(row["id"]), "symbol": row["symbol"], "name": row["name"]}
    return out


def _thesis_cases(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> dict[int, list[dict[str, Any]]]:
    """The newest finished analysis case per security (the investment thesis), by security id."""
    out: dict[int, list[dict[str, Any]]] = {}
    if not analysis_store.available(conn):
        return out
    for case in analysis_store.list_cases(conn, None, limit=1000):
        if case.get("status") not in FINISHED:
            continue
        if portfolio_id is not None and case.get("portfolio_id") not in (None, portfolio_id):
            continue
        out.setdefault(int(case["security_id"]), []).append(case)
    return out


def _unresolved(conn: sqlite3.Connection, index: AliasIndex, *, since: str, until: str) -> list[dict[str, Any]]:
    """Stored news / SEC rows whose security the alias index cannot resolve (``security_id`` empty or unknown).

    ``market_intelligence.load_db_context`` leaves such rows out of its window (a message without a target security is not a
    portfolio message there).  For the event mapping they stay visible as ``unassigned`` instead of disappearing.
    """
    out: list[dict[str, Any]] = []
    for row in conn.execute("SELECT security_id, published_at, title, url FROM news "
                            "WHERE substr(published_at, 1, 10) >= ? AND substr(published_at, 1, 10) <= ?", (since, until)):
        sid = row["security_id"]
        if sid is None or sid not in index:
            out.append({"security_id": None, "published_at": row["published_at"], "headline": row["title"], "source_type": "NEWS", "source_url": row["url"]})
    for row in conn.execute("SELECT security_id, event_date, event_type, title FROM events WHERE event_date >= ? AND event_date <= ?", (since, until)):
        sid = row["security_id"]
        if sid is None or sid not in index:
            out.append({"security_id": None, "published_at": row["event_date"], "headline": row["title"], "source_type": "SEC_FILING", "source_url": None})
    return out


def _roles(security_ids: Sequence[int], *, held: set[int], watched: set[int], theses: dict[int, list[dict[str, Any]]]) -> list[str]:
    roles: list[str] = []
    for sid in security_ids:
        if sid in held:
            roles.append("position")
        if sid in watched:
            roles.append("watchlist")
        if sid in theses:
            roles.append("thesis")
    return sorted(set(roles), key=ROLES.index)


def merged_events(conn: sqlite3.Connection, *, since: Optional[str] = None, until: Optional[str] = None) -> list[dict[str, Any]]:
    """The stored news and SEC events of the window, one entry per real-world message (deterministic dedup)."""
    start, end = _window(since, until)
    context = market_intelligence.load_db_context(conn, since=start, until=end)
    index: AliasIndex = context["alias_index"]
    events = market_intelligence.news_events(context["news"], fetched_at="", alias_index=index)
    events.extend(market_intelligence.sec_events(context["sec_events"], fetched_at=""))
    return market_intelligence.merge_duplicates(events)


def event_rows(conn: sqlite3.Connection, *, since: Optional[str] = None, until: Optional[str] = None,
               portfolio_id: Optional[int] = None) -> list[dict[str, Any]]:
    """One row per deduplicated message, with its target securities and their roles.

    Roles are per security: ``position`` when the security is held (``positions.shares > 0``), ``watchlist`` when it is a
    candidate, ``thesis`` when a finished ``analysis_case`` exists for it.  ``security_ids`` empty means the message could not
    be assigned to a security at all.
    """
    start, end = _window(since, until)
    context = market_intelligence.load_db_context(conn, since=start, until=end)
    index: AliasIndex = context["alias_index"]
    names = _security_names(conn)

    held: set[int] = set()
    for row in conn.execute("SELECT security_id FROM positions WHERE shares > 0"):
        held.add(int(row[0]))
    if portfolio_id is not None:
        held = {int(r[0]) for r in conn.execute(
            "SELECT security_id FROM portfolio_position WHERE portfolio_id = ? AND shares > 0", (int(portfolio_id),))}
    watched = {int(r[0]) for r in conn.execute("SELECT security_id FROM watchlist")}
    theses = _thesis_cases(conn, portfolio_id)

    events = market_intelligence.news_events(context["news"], fetched_at="", alias_index=index)
    events.extend(market_intelligence.sec_events(context["sec_events"], fetched_at=""))
    rows: list[dict[str, Any]] = []
    for event in market_intelligence.merge_duplicates(events):
        sids = sorted({int(m["security_id"]) for m in event.get("matches") or []})
        roles = _roles(sids, held=held, watched=watched, theses=theses)
        rows.append({
            "event_id": event["event_id"],
            "published_at": event["published_at"],
            "event_date": event["event_date"],
            "source": event["source"],
            "source_type": event["source_type"],
            "importance": event["importance"],
            "category": event["category"],
            "headline": event["headline"],
            "source_url": event.get("source_url"),
            "affected_symbols": sorted(set(event.get("affected_symbols") or [])),
            "security_ids": sids,
            "roles": roles,
            "securities": [names.get(sid, {"security_id": sid, "symbol": None, "name": None}) for sid in sids],
            "cases": [c for sid in sids for c in theses.get(sid, [])],
            "duplicates": len(event.get("duplicate_sources") or []),
            "duplicate_sources": list(event.get("duplicate_sources") or []),
        })
    for item in _unresolved(conn, index, since=start, until=end):
        rows.append({
            "event_id": None,
            "published_at": item["published_at"],
            "event_date": item["published_at"],
            "source": None,
            "source_type": item["source_type"],
            "importance": "LOW",
            "category": None,
            "headline": item["headline"],
            "source_url": item["source_url"],
            "affected_symbols": [],
            "security_ids": [],
            "roles": [],
            "securities": [],
            "cases": [],
            "duplicates": 0,
            "duplicate_sources": [],
        })
    rows.sort(key=lambda r: (r["published_at"] or "", r["event_id"] or ""))
    return rows


def for_security(conn: sqlite3.Connection, security_id: int, *, since: Optional[str] = None,
                 until: Optional[str] = None) -> list[dict[str, Any]]:
    """The deduplicated events of one security (position, watchlist candidate or thesis subject)."""
    sid = int(security_id)
    return [r for r in event_rows(conn, since=since, until=until) if sid in r["security_ids"]]


def summary(conn: sqlite3.Connection, *, since: Optional[str] = None, until: Optional[str] = None,
            portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """Counts for the monitoring view: messages per role, and how many messages carry no target security."""
    rows = event_rows(conn, since=since, until=until, portfolio_id=portfolio_id)
    per_role = {role: 0 for role in ROLES}
    for row in rows:
        for role in row["roles"] or ["unassigned"]:
            per_role[role] = per_role.get(role, 0) + 1
    return {
        "since": _window(since, until)[0],
        "until": _window(since, until)[1],
        "messages": len(rows),
        "by_role": per_role,
        "deduplicated": sum(1 for r in rows if r["duplicates"]),
        "unassigned": sum(1 for r in rows if not r["security_ids"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="IM04: Ereignissen die Position / Watchlist-Kandidat / These zuordnen (read-only)")
    parser.add_argument("--db-path", "--db", dest="db_path", type=Path, default=runtime_paths.default_db_path())
    parser.add_argument("--portfolio-id", type=int, default=None, help="nur diese Depot-Positionen (ohne = Gesamt)")
    parser.add_argument("--since", default=None)
    parser.add_argument("--until", default=None)
    parser.add_argument("--symbol", action="append", default=None, help="nur dieses Wertpapier (mehrfach möglich)")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if not Path(args.db_path).exists():
        raise FileNotFoundError(f"Trading DB not found: {args.db_path}")
    conn = viper_reasoning.readonly(str(args.db_path), args.portfolio_id)
    try:
        rows = event_rows(conn, since=args.since, until=args.until, portfolio_id=args.portfolio_id)
        stats = summary(conn, since=args.since, until=args.until, portfolio_id=args.portfolio_id)
    finally:
        conn.close()
    if args.symbol:
        wanted = {str(s).upper() for s in args.symbol}
        rows = [r for r in rows if any((sec["symbol"] or "").upper() in wanted for sec in r["securities"])]
    for row in rows[: int(args.limit)]:
        targets = ", ".join(f"{sec['symbol'] or '?'}[{','.join(row['roles']) or '—'}]" for sec in row["securities"]) or "ohne Zielsecurities"
        print(f"{row['published_at'][:19]}\t{row['source_type']}\t{row['importance']}\t{row['headline']}\t{targets}"
              + (f"\t+{row['duplicates']} Dublette(n)" if row["duplicates"] else ""))
    print(f"{stats['messages']} Meldungen, davon {stats['deduplicated']} mit Dubletten, {stats['unassigned']} ohne Zielsecurities")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
