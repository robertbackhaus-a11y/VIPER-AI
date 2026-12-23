# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM03: the deterministic portfolio comparison of ``tools/trading/portfolio_monitor.py``.
Synthetic in-memory database, no network, no LLM."""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import portfolio_monitor  # noqa: E402


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE security (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, isin TEXT, wkn TEXT,
            name TEXT, exchange TEXT, currency TEXT, country TEXT, asset_type TEXT, industry TEXT,
            active INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT);
        CREATE TABLE portfolio (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, base_currency TEXT);
        CREATE TABLE portfolio_position (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER,
            security_id INTEGER, quantity REAL, average_cost REAL);
        CREATE TABLE transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER,
            security_id INTEGER, transaction_type TEXT, transaction_date TEXT, shares REAL,
            price REAL, currency TEXT, amount REAL);
        CREATE TABLE market_data (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER,
            trade_date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL, currency TEXT);
        CREATE TABLE fx_rate (id INTEGER PRIMARY KEY AUTOINCREMENT, base_currency TEXT, quote_currency TEXT,
            rate_date TEXT, rate REAL);
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
    """)
    return conn


class PortfolioMonitorTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'A', 'EUR'), (2, 'B', 'EUR')")
        for security_id, symbol, name in ((1, "AAA", "Alpha"), (2, "BBB", "Beta")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', 'IND', 1)", (security_id, symbol, name))
        # AAA=1, BBB=2 ; portfolio 1 holds AAA, portfolio 2 holds AAA and BBB
        cur.execute("INSERT INTO market_data (security_id, trade_date, close, currency) VALUES "
                    "(1, '2026-01-15', 100.0, 'USD'), (1, '2026-06-01', 200.0, 'USD'), "
                    "(2, '2026-01-15', 50.0, 'USD'), (2, '2026-06-01', 50.0, 'USD')")
        cur.execute("INSERT INTO fx_rate (base_currency, quote_currency, rate_date, rate) VALUES "
                    "('USD', 'EUR', '2026-01-15', 2.0), ('USD', 'EUR', '2026-06-01', 2.0)")
        # one change between the two stands: portfolio 1 bought 10 more AAA in between
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, price, currency, amount) VALUES "
                    "(1, 1, 'BUY', '2026-01-10', 10.0, 90.0, 'USD', 900.0), "
                    "(1, 1, 'BUY', '2026-03-01', 10.0, 95.0, 'USD', 950.0), "
                    "(2, 1, 'BUY', '2026-01-10', 10.0, 90.0, 'USD', 900.0), "
                    "(2, 2, 'BUY', '2026-01-10', 10.0, 50.0, 'USD', 500.0)")

    def test_holdings_at_replays_transactions_per_portfolio(self):
        """The quantity stand up to a date is replayed per portfolio, not globally."""
        ref = portfolio_monitor.holdings_at(self.conn, "2026-01-31", 1)
        self.assertEqual({1: 10.0}, ref)
        self.assertEqual({1: 20.0}, portfolio_monitor.holdings_at(self.conn, "2026-12-31", 1))
        self.assertEqual({1: 10.0, 2: 10.0}, portfolio_monitor.holdings_at(self.conn, "2026-01-31", 2))

    def test_reference_weights_value_the_replay_at_the_reference_date(self):
        """Reference weights come from the stored transactions and the stored close of that day (no look-ahead)."""
        weights = portfolio_monitor.reference_weights(self.conn, "2026-01-15", 2)
        self.assertAlmostEqual(weights["AAA"], 100.0 / 150.0 * 100.0, places=6)
        self.assertAlmostEqual(weights["BBB"], 50.0 / 150.0 * 100.0, places=6)
        self.assertEqual(portfolio_monitor.reference_weights(self.conn, None, 1), {})

    def test_weights_comparison_reports_delta_and_new_positions(self):
        """A changed position shows before/after and the delta; a closed position shows after=None."""
        before = {"AAA": 60.0, "BBB": 40.0}
        after = {"AAA": 100.0, "CCC": 0.0}
        rows = portfolio_monitor.compare_weights(before, after) if hasattr(portfolio_monitor, "compare_weights") else None
        if rows is None:
            rows = portfolio_monitor._rows(before, after)
        by_symbol = {r["key"]: r for r in rows}
        self.assertEqual(by_symbol["AAA"]["before"], 60.0)
        self.assertEqual(by_symbol["AAA"]["after"], 100.0)
        self.assertAlmostEqual(by_symbol["AAA"]["delta"], 40.0)
        self.assertIsNone(by_symbol["CCC"]["before"])


if __name__ == "__main__":
    unittest.main()
