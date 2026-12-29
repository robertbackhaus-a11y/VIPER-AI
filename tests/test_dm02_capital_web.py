# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.10.0 DM02: cash (balance, deposit, withdrawal) and stock splits through the web endpoints, on a migrated database with demo data."""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
TRADING = ROOT / "tools" / "trading"
sys.path.insert(0, str(TRADING))
sys.path.insert(0, str(ROOT))

from web.app import PORTFOLIO_HEADER, create_app, local_request_allowed  # noqa: E402

MIGRATIONS = ("CapitalState", "CorporateActions", "FXRates", "StrategyAssignments", "SwingLifecycle", "CandidatePromotions", "AnalysisCases", "SecurityMasterAudit",
              "ValuationMetrics", "FundamentalsCompletion", "FundamentalsResearch", "Portfolios", "PortfolioCash", "PortfolioStrategies", "DropSecuritySector",
              "DepotStrategy")
_TMP = tempfile.TemporaryDirectory(prefix="viper-dm02-")
_SCHEMA: Path | None = None


def migrated_schema(folder: str) -> Path:
    """A fresh database with every migration (built once per test module)."""
    path = Path(folder) / "schema.db"
    if not path.exists():
        env = {**os.environ, "VIPER_TRADING_ROOT": folder}
        subprocess.run([sys.executable, str(TRADING / "Initialize-TradingDatabase.py"), "--db-path", str(path)], check=True, capture_output=True, env=env)
        for name in MIGRATIONS:
            subprocess.run([sys.executable, str(TRADING / f"Migrate-Trading{name}.py"), "--db-path", str(path), "--write"], check=True, capture_output=True, env=env)
    return path


class CapitalWebTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        conn = sqlite3.connect(self.db, isolation_level=None)
        conn.execute("INSERT INTO portfolio(name) VALUES ('Zweitdepot')")  # id 2 next to the default depot 1
        conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (1, 'AAA', 'XA0000000011', 'Demo AAA', 'EUR')")
        conn.close()
        self.client = TestClient(create_app(db_path=str(self.db)), base_url="http://127.0.0.1:8765")  # the write guard wants a local Host

    def post(self, url, payload, portfolio=None):
        return self.client.post(url, json=payload, headers={PORTFOLIO_HEADER: str(portfolio)} if portfolio else {})

    def rows(self, sql, args=()):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in conn.execute(sql, args)]
        finally:
            conn.close()

    def book(self, **values):
        body = {"security_id": 1, "currency": "EUR", "strategy": "long_term", **values}
        response = self.client.post("/api/manual-transactions", json=body)
        self.assertEqual(200, response.status_code, response.text)

    def position(self, portfolio_id):
        rows = self.rows("SELECT shares, remaining_cost_basis, realized_gain FROM portfolio_position WHERE portfolio_id = ? AND security_id = 1", (portfolio_id,))
        return rows[0] if rows else None

    def test_deposit_and_withdrawal_move_the_cash_of_the_chosen_depot_only(self):
        self.assertEqual(200, self.post("/api/capital-state", {"mode": "set", "as_of": "2026-01-02", "cash_available": "1000", "save": True}, 2).status_code)
        preview = self.post("/api/capital-state", {"mode": "deposit", "as_of": "2026-01-10", "amount": "250,50"}, 2).json()
        self.assertEqual((1000.0, 1250.5), (preview["before"]["cash_available"], preview["after"]["cash_available"]))
        self.assertEqual(1, len(self.rows("SELECT id FROM portfolio_capital_state")), "the preview writes nothing")
        self.post("/api/capital-state", {"mode": "deposit", "as_of": "2026-01-10", "amount": "250,50", "save": True}, 2)
        self.post("/api/capital-state", {"mode": "withdrawal", "as_of": "2026-01-20", "amount": 100, "save": True}, 2)
        self.assertEqual(1150.5, self.client.get("/api/capital-state", headers={PORTFOLIO_HEADER: "2"}).json()["cash_available"])
        self.assertIsNone(self.client.get("/api/capital-state", headers={PORTFOLIO_HEADER: "1"}).json()["cash_available"])
        self.assertEqual([2, 2, 2], [r["portfolio_id"] for r in self.rows("SELECT portfolio_id FROM portfolio_capital_state")])

    def test_refused_cash_entries_write_nothing(self):
        self.post("/api/capital-state", {"mode": "set", "as_of": "2026-01-10", "cash_available": 100, "save": True}, 1)
        for body, portfolio in (({"mode": "set", "cash_available": 500, "save": True}, None),  # the total of all depots: no default depot
                                ({"mode": "withdrawal", "as_of": "2026-01-11", "amount": 101, "save": True}, 1),  # more than the cash
                                ({"mode": "deposit", "as_of": "2026-01-05", "amount": 10, "save": True}, 1),  # older than the latest state
                                ({"mode": "deposit", "as_of": "2026-01-11", "amount": 10, "save": True}, 2)):  # no state to start from
            self.assertEqual(422, self.post("/api/capital-state", body, portfolio).status_code, body)
        self.assertEqual([100.0], [r["cash_available"] for r in self.rows("SELECT cash_available FROM portfolio_capital_state")])

    def test_split_rebuilds_every_depot_in_one_step_and_a_duplicate_is_refused(self):
        self.book(portfolio_id=1, transaction_type="BUY", trade_date="2026-01-05", shares=10, price=100)
        self.book(portfolio_id=2, transaction_type="BUY", trade_date="2026-01-06", shares=5, price=110)
        split = {"security_id": 1, "effective_date": "2026-03-02", "ratio_numerator": 4, "ratio_denominator": 1}
        preview = self.post("/api/corporate-actions/split", split).json()
        self.assertEqual([40.0, 20.0], [p["shares"] for p in preview["after"]])
        self.assertEqual([], self.rows("SELECT id FROM corporate_action"), "the preview writes nothing")
        self.assertEqual(10.0, self.position(1)["shares"])
        self.assertEqual(200, self.post("/api/corporate-actions/split", {**split, "save": True}).status_code)
        self.assertEqual((40.0, 1000.0), (self.position(1)["shares"], self.position(1)["remaining_cost_basis"]))
        self.assertEqual((20.0, 550.0), (self.position(2)["shares"], self.position(2)["remaining_cost_basis"]))
        self.assertEqual(422, self.post("/api/corporate-actions/split", {**split, "save": True}).status_code)
        self.assertEqual(1, len(self.rows("SELECT id FROM corporate_action")))

    def test_a_failing_rebuild_leaves_no_split_behind(self):
        self.book(portfolio_id=1, transaction_type="BUY", trade_date="2026-01-05", shares=10, price=100)
        manage = self.client.app.state.viper.engine.module("Manage-TradingCorporateActions")
        original = manage.rebuild_position

        def broken(conn, security_id):
            raise RuntimeError("Neuaufbau fehlgeschlagen")
        manage.rebuild_position = broken
        try:
            with self.assertRaises(RuntimeError):
                self.post("/api/corporate-actions/split", {"security_id": 1, "effective_date": "2026-03-02", "ratio_numerator": 2, "ratio_denominator": 1, "save": True})
        finally:
            manage.rebuild_position = original
        self.assertEqual([], self.rows("SELECT id FROM corporate_action"))
        self.assertEqual(10.0, self.position(1)["shares"])

    def test_manual_chain_buy_sale_dividend_deposit_split_keeps_the_figures(self):
        self.book(portfolio_id=1, transaction_type="BUY", trade_date="2026-01-05", shares=10, price=100, fees=10)
        self.book(portfolio_id=1, transaction_type="SELL", trade_date="2026-02-05", shares=4, price=120, fees=5, kapest=10)
        self.book(portfolio_id=1, transaction_type="DIVIDEND", trade_date="2026-02-20", shares=6, gross=12, withholding_tax=5)
        self.assertEqual((6.0, 606.0, 71.0), tuple(self.position(1).values()))  # 1010 x 6/10; 480 - 5 - 404 before taxes
        self.post("/api/capital-state", {"mode": "set", "as_of": "2026-02-21", "cash_available": 5000, "save": True}, 1)
        self.post("/api/capital-state", {"mode": "deposit", "as_of": "2026-02-22", "amount": 500, "save": True}, 1)
        self.post("/api/corporate-actions/split", {"security_id": 1, "effective_date": "2026-03-02", "ratio_numerator": 2, "ratio_denominator": 1, "save": True})
        self.assertEqual((12.0, 606.0, 71.0), tuple(self.position(1).values()))  # the split invents neither a gain nor a booking
        self.assertEqual(5500.0, self.client.get("/api/capital-state", headers={PORTFOLIO_HEADER: "1"}).json()["cash_available"])
        self.assertEqual(3, len(self.rows("SELECT id FROM transactions")))


class LocalRequestGuardTest(unittest.TestCase):
    def test_only_this_local_server_may_read_or_write(self):
        """Reads need the local Host too (DNS rebinding must not read the portfolio); writes also a matching Origin."""
        local, foreign = "http://127.0.0.1:8765", "http://evil.example:8765"
        for method, host, origin, allowed in (
            ("GET", "127.0.0.1:8765", None, True), ("GET", "localhost:8765", foreign, True),  # a cross-site read cannot see the answer: the browser blocks it
            ("POST", "127.0.0.1:8765", local, True), ("POST", "localhost:8765", None, True),
            ("GET", "evil.example:8765", None, False), ("HEAD", "evil.example:8765", None, False), ("POST", "evil.example:8765", None, False),
            ("POST", "127.0.0.1:8765", foreign, False), ("GET", "127.0.0.1:9999", None, False), ("GET", None, None, False),
        ):
            self.assertEqual(allowed, local_request_allowed(method, host, origin, 8765), (method, host, origin))


if __name__ == "__main__":
    unittest.main()
