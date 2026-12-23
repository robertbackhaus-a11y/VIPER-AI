# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM01: the deterministic comparison of ``tools/trading/thesis_monitor.py`` - today's data against the fingerprint of the last finished
analysis case.  Synthetic in-memory database, no network, no LLM."""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import analysis_store  # noqa: E402
import thesis_monitor  # noqa: E402


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE security (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, name TEXT);
        CREATE TABLE positions (security_id INTEGER PRIMARY KEY, shares REAL NOT NULL DEFAULT 0);
        CREATE TABLE market_data (security_id INTEGER, trade_date TEXT);
        CREATE TABLE news (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, published_at TEXT, title TEXT, publisher TEXT, is_material INTEGER DEFAULT 0);
        CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, event_date TEXT, event_type TEXT, title TEXT);
        CREATE TABLE fundamentals (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, period_end TEXT);
        CREATE TABLE valuation_metrics (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, as_of TEXT);
        CREATE TABLE portfolios (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);
        INSERT INTO security(id, symbol, name) VALUES (1, 'MSFT', 'Microsoft'), (2, 'ROG.SW', 'Sonova');
    """)
    conn.executescript(analysis_store.SCHEMA_SQL)  # the real analysis_case/analysis_step schema
    return conn


def _observation(engine_action="HOLD", fundamentals_id=None, valuation_id=None):
    return {"engine": {"action": engine_action}, "fundamentals": {"id": fundamentals_id}, "valuation": {"id": valuation_id}}


class ThesisMonitorTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        self.conn.execute("INSERT INTO positions(security_id, shares) VALUES (1, 10.0)")
        self.conn.execute("INSERT INTO market_data(security_id, trade_date) VALUES (1, '2026-01-15')")

    def _finish_case(self, fingerprint, status="DONE", valid_until=None, security_id=1):
        case_id = analysis_store.create_case(self.conn, security_id=security_id, question="These?", thread_id="t",
                                             as_of="2026-01-15", model="test")
        analysis_store.finish_case(self.conn, case_id, status=status, result={}, data_as_of="2026-01-15", action="HOLD",
                                   engine_action="HOLD", confidence="medium", valid_until=valid_until, fingerprint=fingerprint)
        return case_id

    def test_unchanged_when_nothing_moved(self):
        """Same fingerprint as the finished case: unchanged, no staleness reason."""
        fp = thesis_monitor.viper_reasoning.fingerprint(self.conn, 1, _observation())
        self._finish_case(fp, valid_until="2099-01-01")
        row = thesis_monitor.compare_security(self.conn, 1, date(2026, 1, 20), _observation())
        self.assertEqual("unchanged", row["comparison"])
        self.assertEqual([], row["staleness"])
        self.assertEqual(1, row["last_case"]["id"])

    def test_changed_fundamentals_is_relevant(self):
        """New fundamentals and a changed engine action: the thesis was made on other data."""
        fp = thesis_monitor.viper_reasoning.fingerprint(self.conn, 1, _observation())
        self._finish_case(fp, valid_until="2099-01-01")
        self.conn.execute("INSERT INTO fundamentals(security_id, period_end) VALUES (1, '2026-03-31')")
        row = thesis_monitor.compare_security(self.conn, 1, date(2026, 1, 20), _observation(engine_action="ADD"))
        self.assertEqual("relevant", row["comparison"])
        kinds = {c["key"]: c["kind"] for c in row["changes"]}
        self.assertEqual("substantive", kinds["fundamentals"])
        self.assertEqual("substantive", kinds["engine_action"])
        self.assertIn("neue Fundamentaldaten", row["staleness"])

    def test_new_price_only_is_new_data_not_relevant(self):
        """A new trading day alone is not a substantive change to the thesis input."""
        fp = thesis_monitor.viper_reasoning.fingerprint(self.conn, 1, _observation())
        self._finish_case(fp, valid_until="2099-01-01")
        self.conn.execute("INSERT INTO market_data(security_id, trade_date) VALUES (1, '2026-01-16')")
        row = thesis_monitor.compare_security(self.conn, 1, date(2026, 1, 20), _observation())
        self.assertEqual("new_data", row["comparison"])
        kinds = {c["key"]: c["kind"] for c in row["changes"]}
        self.assertEqual("new_data", kinds["market_data"])

    def test_missing_or_stale_reference(self):
        """No finished case: no comparison.  An expired validity is reported as staleness."""
        row = thesis_monitor.compare_security(self.conn, 2, date(2026, 1, 20), _observation())
        self.assertEqual("no_reference", row["comparison"])
        self.assertIsNone(row["last_case"])
        fp = thesis_monitor.viper_reasoning.fingerprint(self.conn, 1, _observation())
        self._finish_case(fp, valid_until="2020-01-01")
        row = thesis_monitor.compare_security(self.conn, 1, date(2026, 1, 20), _observation())
        self.assertTrue(any("Gültigkeit abgelaufen" in reason for reason in row["staleness"]))

    def test_compare_all_orders_by_symbol_and_uses_finished_cases_only(self):
        """A RUNNING case is not a reference stand."""
        fp = thesis_monitor.viper_reasoning.fingerprint(self.conn, 1, _observation())
        self._finish_case(fp, valid_until="2099-01-01")
        analysis_store.create_case(self.conn, security_id=2, question="?", thread_id="t2", as_of="2026-01-15", model="test")
        rows = thesis_monitor.compare_all(self.conn)
        self.assertEqual(["MSFT"], [r["symbol"] for r in rows])
        self.assertEqual("DONE", rows[0]["last_case"]["status"])  # the RUNNING case of security 2 is no reference stand
        self.assertEqual("unchanged", thesis_monitor.compare_security(self.conn, 1, observation=_observation())["comparison"])


class RunMemoTest(unittest.TestCase):
    """F-09: inside one run the portfolio-wide composition is shared, the part of one security is never handed to another."""

    def test_construction_context_is_derived_per_security(self):
        conn = _db()
        self.addCleanup(conn.close)
        composition = {"composition": {
            "holdings": [{"security_id": 1, "name": "Microsoft", "weight_pct": 30.0}, {"security_id": 2, "name": "Sonova", "weight_pct": 5.0}],
            "concentration": {"largest_companies": [], "single_name_limit_pct": 10.0},
            "correlation": {"clusters": [{"security_ids": [1], "members": ["MSFT"], "weight_pct": 30.0}], "limit_pct": 25.0},
            "etf_overlap": {"pairs": []}, "findings": [], "totals": {"cash_share_pct": 2.0}}}
        first = thesis_monitor.viper_reasoning._construction_context(conn, 1, None, composition)
        second = thesis_monitor.viper_reasoning._construction_context(conn, 2, None, composition)
        self.assertEqual((first["weight_pct"], second["weight_pct"]), (30.0, 5.0))
        self.assertEqual(first["cluster"]["members"], ["MSFT"])
        self.assertIsNone(second["cluster"])


if __name__ == "__main__":
    unittest.main()
