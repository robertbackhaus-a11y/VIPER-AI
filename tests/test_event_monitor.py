# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM04: deterministic mapping of stored news / SEC events to positions, watchlist candidates and investment theses.

Synthetic in-memory database, no network, no LLM.  The dedup rules themselves are the ones the market-intelligence
report already uses (:func:`market_intelligence.merge_duplicates`); this test only proves they are applied and that the
mapping roles come from the stored data.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import analysis_store  # noqa: E402
import event_monitor  # noqa: E402


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE security (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, name TEXT, isin TEXT, wkn TEXT, asset_type TEXT);
        CREATE TABLE positions (security_id INTEGER PRIMARY KEY, shares REAL NOT NULL DEFAULT 0);
        CREATE TABLE watchlist (security_id INTEGER PRIMARY KEY, status TEXT, priority INTEGER);
        CREATE TABLE news (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, published_at TEXT,
                          title TEXT, summary TEXT, url TEXT, publisher TEXT);
        CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, event_date TEXT,
                            event_type TEXT, title TEXT, notes TEXT);
        INSERT INTO security(id, symbol, name) VALUES (1, 'MSFT', 'Microsoft'), (2, 'ROG.SW', 'Sonova');
    """)
    conn.executescript(analysis_store.SCHEMA_SQL)
    return conn


class EventMonitorTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        self.conn.execute("INSERT INTO positions(security_id, shares) VALUES (1, 10.0)")  # MSFT held
        self.conn.execute("INSERT INTO watchlist(security_id, status) VALUES (2, 'CANDIDATE')")  # Sonova candidate

    def _news(self, security_id, published_at, title, url, publisher="Reuters"):
        self.conn.execute("INSERT INTO news(security_id, published_at, title, url, publisher) VALUES (?, ?, ?, ?, ?)",
                         (security_id, published_at, title, url, publisher))

    def _thesis(self, security_id):
        case_id = analysis_store.create_case(self.conn, security_id=security_id, question="These?", thread_id="t",
                                            as_of="2026-01-15", model="test")
        analysis_store.finish_case(self.conn, case_id, status="DONE", result={}, data_as_of="2026-01-15",
                                   action="HOLD", engine_action="HOLD", confidence="medium", valid_until=None, fingerprint=None)
        return case_id

    def test_same_message_from_two_sources_appears_once(self):
        """The same headline / URL stored twice (two sources) is one mapped message with duplicate_sources."""
        self._news(1, "2026-01-15T08:00:00", "Microsoft raises dividend guidance", "https://example.com/a?utm_source=x")
        self._news(1, "2026-01-15T09:00:00", "Microsoft raises dividend guidance", "https://example.com/a")
        rows = event_monitor.event_rows(self.conn, since="2026-01-01", until="2026-12-31")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["duplicates"], 1)
        self.assertEqual(len(rows[0]["duplicate_sources"]), 1)
        self.assertEqual(rows[0]["security_ids"], [1])
        self.assertEqual(rows[0]["roles"], ["position"])

    def test_event_without_target_security_is_reported_unassigned(self):
        """A stored message whose security_id is unknown is not dropped: it is an unassigned row."""
        self._news(None, "2026-01-15T08:00:00", "Unrelated market wrap", "https://example.com/wrap")
        self.conn.execute("INSERT INTO events(security_id, event_date, event_type, title) VALUES (999, '2026-01-16', '8-K', 'Unknown issuer')")
        rows = event_monitor.event_rows(self.conn, since="2026-01-01", until="2026-12-31")
        unassigned = [r for r in rows if not r["security_ids"]]
        self.assertEqual(len(unassigned), 2)
        self.assertEqual({r["source_type"] for r in unassigned}, {"NEWS", "SEC_FILING"})
        stats = event_monitor.summary(self.conn, since="2026-01-01", until="2026-12-31")
        self.assertEqual(stats["unassigned"], 2)
        self.assertEqual(stats["by_role"]["unassigned"], 2)

    def test_roles_come_from_positions_watchlist_and_finished_thesis(self):
        self._news(1, "2026-01-15T08:00:00", "Microsoft beats estimates", "https://example.com/msft")
        self._news(2, "2026-01-15T08:00:00", "Sonova guides lower", "https://example.com/rog")
        self._thesis(2)
        rows = event_monitor.event_rows(self.conn, since="2026-01-01", until="2026-12-31")
        by_symbol = {r["security_ids"][0]: r for r in rows}
        self.assertEqual(by_symbol[1]["roles"], ["position"])
        self.assertEqual(by_symbol[2]["roles"], ["watchlist", "thesis"])
        self.assertEqual(len(by_symbol[2]["cases"]), 1)

    def test_for_security_filters_and_window_applies(self):
        self._news(1, "2026-01-15T08:00:00", "Inside the window", "https://example.com/in")
        self._news(1, "2025-06-01T08:00:00", "Outside the window", "https://example.com/out")
        rows = event_monitor.for_security(self.conn, 1, since="2026-01-01", until="2026-12-31")
        self.assertEqual([r["headline"] for r in rows], ["Inside the window"])

    def test_portfolio_scope_limits_held_positions(self):
        self.conn.execute("CREATE TABLE portfolio_position (portfolio_id INTEGER, security_id INTEGER, shares REAL)")
        self.conn.execute("INSERT INTO portfolio_position VALUES (7, 2, 5.0)")
        self._news(1, "2026-01-15T08:00:00", "Held elsewhere", "https://example.com/other")
        rows = event_monitor.event_rows(self.conn, since="2026-01-01", until="2026-12-31", portfolio_id=7)
        self.assertEqual(rows[0]["roles"], [])  # MSFT is not held in portfolio 7


if __name__ == "__main__":
    unittest.main()
