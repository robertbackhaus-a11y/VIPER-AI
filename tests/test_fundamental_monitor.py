# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM02: the deterministic fundamental/valuation comparison of ``tools/trading/fundamental_monitor.py``.
Synthetic in-memory database, no network, no LLM."""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import fundamental_monitor  # noqa: E402
import valuation_metrics  # noqa: E402


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE fundamentals (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER, period_end TEXT,
            period_type TEXT, filing_date TEXT, fetched_at TEXT, currency TEXT, revenue REAL, net_income REAL,
            eps_basic REAL, eps_diluted REAL, operating_cash_flow REAL, free_cash_flow REAL, cash REAL,
            total_debt REAL, total_equity REAL, shares_outstanding REAL);
    """)
    return conn


class FundamentalMonitorTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)

    def test_margin_and_debt_jump_are_reported(self):
        """A changed margin/net-debt basis shows the before/after value and the delta."""
        before = {"net_margin_pct": 20.0, "net_debt": -1.0e9, "revenue": 100.0}
        after = {"net_margin_pct": 35.0, "net_debt": 4.0e9, "revenue": 100.0}
        rows = fundamental_monitor.compare_metrics(before, after, ("net_margin_pct", "net_debt", "revenue"),
                                                  ("currency", "period_type", "period_end"))
        by_key = {r["metric"]: r for r in rows}
        self.assertTrue(by_key["net_margin_pct"]["changed"])
        self.assertEqual((20.0, 35.0), (by_key["net_margin_pct"]["before"], by_key["net_margin_pct"]["after"]))
        self.assertEqual(15.0, round(by_key["net_margin_pct"]["delta"], 6))
        self.assertTrue(by_key["net_debt"]["changed"])
        self.assertFalse(by_key["revenue"]["changed"])

    def test_different_period_type_is_not_comparable(self):
        """A metric change across a period-type switch is flagged as not comparable, not as a change."""
        before = {"currency": "EUR", "period_type": "annual", "period_end": "2025-12-31", "net_margin_pct": 20.0}
        after = {"currency": "EUR", "period_type": "quarterly", "period_end": "2026-06-30", "net_margin_pct": 35.0}
        notes = fundamental_monitor._basis_notes(before, after, fundamental_monitor.FUNDAMENTAL_BASIS,
                                                {"currency": "Waehrung", "period_type": "Periodenart",
                                                 "period_end": "Periodenende"})
        rows = fundamental_monitor.compare_metrics(before, after, ("net_margin_pct",),
                                                 fundamental_monitor.FUNDAMENTAL_BASIS)
        self.assertTrue(any("Periodenart" in n for n in notes))
        self.assertFalse(rows[0]["comparable"])
        self.assertEqual("not_comparable", fundamental_monitor.classify(rows, notes))

    def test_comparable_when_basis_is_the_same(self):
        before = {"currency": "USD", "period_type": "annual", "period_end": "2025-12-31", "net_margin_pct": 20.0}
        after = {"currency": "USD", "period_type": "annual", "period_end": "2025-12-31", "net_margin_pct": 20.0}
        notes = fundamental_monitor._basis_notes(before, after, fundamental_monitor.FUNDAMENTAL_BASIS,
                                                {"currency": "Waehrung", "period_type": "Periodenart",
                                                 "period_end": "Periodenende"})
        rows = fundamental_monitor.compare_metrics(before, after, ("net_margin_pct",),
                                                 fundamental_monitor.FUNDAMENTAL_BASIS)
        self.assertEqual([], notes)
        self.assertEqual("unchanged", fundamental_monitor.classify(rows, notes))
        self.assertTrue(rows[0]["comparable"])

    def test_shares_conflict_detected_on_a_fundamentals_row(self):
        """A stored share count off by orders of magnitude from net_income/eps is rejected with a reason."""
        self.conn.execute("INSERT INTO fundamentals(security_id, period_end, period_type, filing_date, currency,"
                          " net_income, eps_diluted, shares_outstanding) VALUES (1, '2025-12-31', 'annual',"
                          " '2026-02-01', 'USD', 1000.0, 10.0, 500000000.0)")
        row = fundamental_monitor._fundamentals_row(self.conn, 1, "2026-06-30")
        self.assertIsNotNone(row)
        conflict = valuation_metrics.shares_conflict(row)
        self.assertIsNotNone(conflict)
        self.assertIn("inconsistent", conflict)
        self.conn.execute("UPDATE fundamentals SET shares_outstanding = 100.0 WHERE security_id = 1")
        self.assertIsNone(valuation_metrics.shares_conflict(fundamental_monitor._fundamentals_row(self.conn, 1, "2026-06-30")))

    def test_period_not_visible_yet_is_excluded(self):
        """A period whose filing date is after the as_of date is not the visible row (visibility rule reused)."""
        self.conn.execute("INSERT INTO fundamentals(security_id, period_end, period_type, filing_date, currency,"
                          " net_income, eps_diluted, shares_outstanding) VALUES (1, '2026-06-30', 'quarterly',"
                          " '2026-08-01', 'USD', 1000.0, 10.0, 100.0)")
        self.conn.execute("INSERT INTO fundamentals(security_id, period_end, period_type, filing_date, currency,"
                          " net_income, eps_diluted, shares_outstanding) VALUES (1, '2025-12-31', 'annual',"
                          " '2026-02-01', 'USD', 900.0, 9.0, 100.0)")
        row = fundamental_monitor._fundamentals_row(self.conn, 1, "2026-06-30")
        self.assertEqual("2025-12-31", row["period_end"])


if __name__ == "__main__":
    unittest.main()
