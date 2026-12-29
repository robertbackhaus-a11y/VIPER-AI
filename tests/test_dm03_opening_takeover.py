# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.10.0 DM03: takeover of an existing holding at a takeover day without its earlier purchases.

The takeover is one manual OPENING entry stored as a TRANSFERIN row with its origin in the notes; no BUY is invented.  It enters the depot
history at its market value of the takeover day, so the gain made before is no return.
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "trading"))
sys.path.insert(0, str(ROOT))

import investment_review as ir  # noqa: E402
import manual_transactions as mt  # noqa: E402
import portfolio_history as ph  # noqa: E402
import portfolio_risk_profile as prp  # noqa: E402
from tests.test_dm02_capital_web import migrated_schema  # noqa: E402
from web.app import create_app  # noqa: E402

_TMP = tempfile.TemporaryDirectory(prefix="viper-dm03-")
D1, D2, D3, D4 = "2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15"


class TakeoverTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        self.conn = sqlite3.connect(self.db, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("INSERT INTO portfolio(name) VALUES ('Zweitdepot')")
        for sid, symbol in ((1, "AAA"), (2, "BBB")):
            self.conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (?, ?, ?, ?, 'EUR')", (sid, symbol, f"XA00000000{sid}1", f"Demo {symbol}"))

    def tearDown(self):
        self.conn.close()

    def prices(self, sid, closes):
        for day, close in closes.items():
            self.conn.execute("INSERT INTO market_data(security_id, trade_date, close, currency) VALUES (?, ?, ?, 'EUR')", (sid, day, close))

    def takeover(self, **extra):
        values = {"transaction_type": "OPENING", "portfolio_id": 1, "security_id": 2, "trade_date": D3, "shares": 10, "price": 100, "currency": "EUR",
                  "original_purchase_date": "2019-06-01", "strategy": "long_term", **extra}
        return mt.create(self.conn, values)

    def count(self, table):
        return self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_takeover_is_stored_with_its_origin_strategy_and_cash_and_no_invented_buy(self):
        self.takeover(shares=100, price="42,50", opening_cash="2500")
        position = self.conn.execute("SELECT shares, remaining_cost_basis, invested_amount FROM portfolio_position WHERE portfolio_id = 1 AND security_id = 2").fetchone()
        self.assertEqual((100.0, 4250.0, 0.0), tuple(position))  # cost basis = shares x average price; no invested purchase
        row = self.conn.execute("SELECT transaction_type, notes FROM transactions").fetchone()
        self.assertEqual("TRANSFERIN", row["transaction_type"])
        notes = mt._notes(row["notes"])
        self.assertEqual((True, D3, "2019-06-01"), (notes["opening_takeover"], notes["takeover_date"], notes["original_purchase_date"]))
        self.assertEqual(0, self.conn.execute("SELECT COUNT(*) FROM transactions WHERE transaction_type = 'BUY'").fetchone()[0])
        assignment = self.conn.execute("SELECT strategy_type FROM strategy_assignment WHERE security_id = 2 AND portfolio_id = 1 AND effective_to IS NULL").fetchone()
        self.assertEqual("long_term", assignment[0])
        self.assertEqual([(D3, 2500.0, 1)], [tuple(r) for r in self.conn.execute("SELECT as_of, cash_available, portfolio_id FROM portfolio_capital_state")])
        self.assertTrue(ph.transactions(self.conn)[0]["opening_takeover"])

    def test_takeover_creates_no_return_on_the_takeover_day(self):
        # Sollwert: held position 1.000 EUR, takeover with cost basis 1.000 EUR and market value 1.500 EUR -> daily return 0 %
        self.prices(1, {D1: 100, D2: 100, D3: 100, D4: 100})
        self.prices(2, {D1: 150, D2: 150, D3: 150, D4: 150})
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 1, "trade_date": D1, "shares": 10, "price": 100, "strategy": "long_term"})
        self.takeover()
        points = {p["date"]: p for p in ph.portfolio_history(self.conn, D4, portfolio_id=1)["points"]}
        self.assertEqual((2500.0, 2000.0, 1500.0), (points[D3]["market_value_eur"], points[D3]["invested_eur"], points[D3]["flow_eur"]))
        self.assertEqual(0.0, ph.performance(list(points.values()), D2, D4)["twr_pct"])
        self.assertEqual([0.0, 0.0, 0.0], [round(r, 10) for r in prp.daily_return_series(list(points.values()))])  # volatility and drawdown see no jump

    def test_takeover_without_a_price_has_an_unknown_flow_not_an_estimated_one(self):
        self.prices(1, {D1: 100, D2: 100, D3: 100, D4: 100})
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 1, "trade_date": D1, "shares": 10, "price": 100, "strategy": "long_term"})
        self.takeover()
        points = ph.portfolio_history(self.conn, D4, portfolio_id=1)["points"]
        day = next(p for p in points if p["date"] == D3)
        self.assertIsNone(day["flow_eur"])
        self.assertFalse(ph.performance(points, D2, D4)["available"])

    def test_depot_transfer_moves_its_market_value_and_creates_no_return(self):
        # Sollwert: 10 AAA bought at 100, worth 150 when moved from depot 1 to depot 2 (which holds 10 BBB at 150): 0 % in both depots and in the total
        self.prices(1, {D1: 100, D2: 150, D3: 150, D4: 150})
        self.prices(2, {D1: 150, D2: 150, D3: 150, D4: 150})
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 1, "trade_date": D1, "shares": 10, "price": 100, "strategy": "long_term"})
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 2, "security_id": 2, "trade_date": D1, "shares": 10, "price": 150, "strategy": "long_term"})
        mt.create(self.conn, {"transaction_type": "TRANSFER", "portfolio_id": 1, "target_portfolio_id": 2, "security_id": 1, "trade_date": D3, "shares": 10})
        for depot, flow in ((1, -1500.0), (2, 1500.0), (None, 0.0)):
            points = ph.portfolio_history(self.conn, D4, portfolio_id=depot)["points"]
            self.assertEqual(flow, next(p for p in points if p["date"] == D3)["flow_eur"], depot)
            self.assertEqual(0.0, ph.performance(points, D2, D4)["twr_pct"], depot)

    def test_a_failing_step_after_the_booking_leaves_nothing_behind(self):
        """Booking, strategy assignment and the follow-up step (results, cash) are one transaction: a failure in the follow-up keeps nothing."""
        before = self.count("transactions"), self.count("strategy_assignment"), self.count("swing_campaign")
        original = mt.recompute_manual_results
        mt.recompute_manual_results = lambda *_args: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked"))
        try:
            with self.assertRaises(sqlite3.OperationalError):
                mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 1, "trade_date": D1, "shares": 10, "price": 100,
                                      "strategy": "long_term"})
        finally:
            mt.recompute_manual_results = original
        self.assertEqual(before, (self.count("transactions"), self.count("strategy_assignment"), self.count("swing_campaign")))

    def test_review_names_the_opening_holding_and_counts_the_result_from_the_takeover(self):
        self.prices(2, {D3: 150, D4: 165})
        self.takeover()
        sequence = ir.decision_sequences(self.conn, 1, until=D4)[0]
        self.assertEqual("anfangsbestand", sequence["events"][0]["kind"])
        self.assertEqual({"takeover_date": D3, "original_purchase_date": "2019-06-01"}, sequence["opening_takeover"])
        self.assertTrue(any("Anfangsbestand" in g and "2019-06-01" in g for g in sequence["data_gaps"]))
        performance = ir.performance_attribution(self.conn, 1, until=D4)["positions"][0]
        self.assertEqual(150.0, performance["result_eur"])  # 10 x (165 - 150): not 10 x (165 - 100)

    def test_takeovers_that_would_count_twice_or_lack_inputs_are_refused_and_write_nothing(self):
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 2, "security_id": 2, "trade_date": D2, "shares": 1, "price": 100, "strategy": "long_term"})
        self.takeover()
        before = self.count("transactions"), self.count("swing_campaign"), self.count("portfolio_capital_state")
        for extra in ({}, {"trade_date": D4},  # a second takeover of the same position
                      {"portfolio_id": 2},  # the depot already has a row of the security before the takeover day
                      {"portfolio_id": 2, "trade_date": D4, "price": None},  # no cost basis: never silently 0
                      {"security_id": 1, "strategy": None},  # no strategy
                      {"security_id": 1, "strategy": "swing"},  # Swing without an explicit campaign start
                      {"security_id": 1, "strategy": "swing", "campaign_opened_at": D2}):  # campaign start before the takeover
            with self.assertRaises(mt.ManualTransactionError, msg=extra):
                self.takeover(**extra)
        self.assertEqual(before, (self.count("transactions"), self.count("swing_campaign"), self.count("portfolio_capital_state")))

    def test_swing_takeover_with_an_explicit_campaign_start_opens_the_campaign(self):
        self.takeover(strategy="swing", campaign_opened_at=D3)
        campaign = self.conn.execute("SELECT opened_at, original_quantity, status FROM swing_campaign WHERE security_id = 2").fetchone()
        self.assertEqual((D3, 10.0, "open"), tuple(campaign))

    def test_split_after_the_takeover_day_adjusts_the_shares(self):
        self.takeover(shares=100, price=42.5)
        effective = (date.today() - timedelta(days=1)).isoformat()
        manage = TestClient(create_app(db_path=str(self.db)), base_url="http://127.0.0.1:8765")
        response = manage.post("/api/corporate-actions/split", json={"security_id": 2, "effective_date": effective, "ratio_numerator": 2, "ratio_denominator": 1, "save": True})
        self.assertEqual(200, response.status_code, response.text)
        position = self.conn.execute("SELECT shares, remaining_cost_basis FROM portfolio_position WHERE portfolio_id = 1 AND security_id = 2").fetchone()
        self.assertEqual((200.0, 4250.0), tuple(position))


if __name__ == "__main__":
    unittest.main()
