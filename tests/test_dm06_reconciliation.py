# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.10.0 DM06: reconciliation with the broker and the interplay of the input ways (file import, single entry, table entry, transfer,
correction, exchange rate, cash), with target values worked out by hand."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "trading"))
sys.path.insert(0, str(ROOT))

import broker_reconciliation as br  # noqa: E402
import manual_transactions as mt  # noqa: E402
import transaction_import as ti  # noqa: E402
import universal_import as ui  # noqa: E402
from tests.test_dm02_capital_web import migrated_schema  # noqa: E402

_TMP = tempfile.TemporaryDirectory(prefix="viper-dm06-")
BANK = "Datum;Art;ISIN;Stück;Kurs;Betrag;Gebühren;Währung\n02.03.2026;Kauf;XA0000000011;10;100,00;1.000,00;1,00;EUR\n".encode()


class ReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        self.conn = sqlite3.connect(self.db, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("INSERT INTO portfolio(name) VALUES ('Zweitdepot')")
        self.conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (1, 'AAA', 'XA0000000011', 'Demo AAA', 'EUR')")
        self.conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (2, 'BBB', 'XA0000000021', 'Demo BBB', 'USD')")
        self.conn.execute("INSERT INTO portfolio_capital_state(as_of, base_currency, cash_available, source, quality, portfolio_id) "
                          "VALUES ('2026-03-01', 'EUR', 1000, 'manuell', 'available', 1)")

    def tearDown(self):
        self.conn.close()

    def import_bank_file(self, portfolio_id=1):
        result = ui.normalize(BANK, {}, self.conn, portfolio_id)
        if not result["canonical"]:
            return result
        path = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.csv"
        path.write_text(ui.canonical_csv(result["canonical"]), encoding="utf-8")
        options = ti.ImportOptions(portfolio_id=portfolio_id, strategies=(("XA0000000011", "long_term"),))
        plan = ti.build_import_plan(self.conn, path, adapter=ti.CANONICAL_ADAPTER, options=options)
        ti.apply_import_plan(self.conn, plan, expected_plan_token=plan.plan_token)
        return result

    def position(self, portfolio_id, security_id):
        row = self.conn.execute("SELECT shares, round(remaining_cost_basis, 2), round(COALESCE(realized_gain, 0), 2) FROM portfolio_position "
                                "WHERE portfolio_id = ? AND security_id = ?", (portfolio_id, security_id)).fetchone()
        return tuple(row) if row else None

    def cash(self, portfolio_id=1):
        return self.conn.execute("SELECT cash_available FROM portfolio_capital_state WHERE portfolio_id = ? ORDER BY as_of DESC, id DESC LIMIT 1", (portfolio_id,)).fetchone()[0]

    def test_all_input_ways_together_keep_cost_basis_results_and_cash(self):
        self.import_bank_file()  # file: buy 10 x 100 + 1 fee -> cost basis 1001
        sell = mt.create(self.conn, {"transaction_type": "SELL", "portfolio_id": 1, "security_id": 1, "trade_date": "2026-03-05", "shares": 4, "price": 110,
                                     "fees": 1, "kapest": 2, "adjust_cash": True})
        self.assertEqual((6.0, 600.6, 38.6), self.position(1, 1))  # 440 - 1 - 4 x 100.10
        self.assertTrue(mt.batch(self.conn, [{"transaction_type": "Dividende", "trade_date": "2026-03-06", "isin": "XA0000000011", "gross": "5", "taxes": "1,25"}],
                                 {"portfolio_id": 1, "adjust_cash": True}, write=True)["written"])
        mt.create(self.conn, {"transaction_type": "TRANSFER", "portfolio_id": 1, "target_portfolio_id": 2, "security_id": 1, "trade_date": "2026-03-09", "shares": 3})
        self.assertEqual(((3.0, 300.3, 38.6), (3.0, 300.3, 0.0)), (self.position(1, 1), self.position(2, 1)))  # no gain or loss from the transfer
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 2, "trade_date": "2026-03-10", "shares": 10, "price": 54.25,
                              "currency": "USD", "fx_rate": 1.085, "fees": 1, "strategy": "long_term", "adjust_cash": True})
        self.assertEqual((10.0, 501.0, 0.0), self.position(1, 2))  # 542.50 USD / 1.085 = 500 EUR + 1 fee
        values = mt.form_values(self.conn, sell["transaction_id"])
        mt.correct(self.conn, sell["transaction_id"], {**values, "price": 112, "gross": None, "net": None}, write=True)  # historical correction of the sale price
        self.assertEqual((3.0, 300.3, 46.6), self.position(1, 1))
        self.assertEqual(939.75, self.cash())  # 1000 + 437 (sale) + 3.75 (dividend) - 501 (buy); the correction leaves the cash to the user
        again = self.import_bank_file()  # the same file once more: nothing new
        self.assertEqual(("skipped", "bereits gebucht"), (again["rows"][0]["status"], again["rows"][0]["message"][:15]))
        result = br.reconcile(self.conn, 1, [{"security": "XA0000000011", "shares": "3", "cost_basis": "300,30"},
                                             {"security": "BBB", "shares": 10, "cost_basis": 501}], cash="939,75")
        self.assertEqual((0, []), (result["differences"], result["duplicates"]))

    def test_differences_are_shown_and_nothing_is_written(self):
        self.import_bank_file()
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 2, "trade_date": "2026-03-10", "shares": 5, "price": 50,
                              "currency": "USD", "strategy": "long_term"})
        before = self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        result = br.reconcile(self.conn, 1, [{"security": "XA0000000011", "shares": 9, "cost_basis": 1001.5}, {"security": "XA0000000099", "shares": 1}],
                              cash=1200)
        status = {p["security"]: (p["status"], p.get("shares_diff"), p.get("cost_diff")) for p in result["positions"]}
        self.assertEqual(("Abweichung: Stückzahl, Einstand", -1.0, 0.5), status["XA0000000011"])
        self.assertEqual("unbekannt", status["XA0000000099"][0])
        self.assertEqual("nur in VIPER-AI", status["XA0000000021"][0])
        self.assertEqual((1000.0, 1200.0, 200.0, "Abweichung"), tuple(result["cash"][k] for k in ("viper", "broker", "diff", "status")))
        self.assertEqual(4, result["differences"])
        self.assertEqual(before, self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
        self.assertEqual("offen", br.reconcile(self.conn, 2, [])["cash"]["status"])

    def test_a_booking_entered_by_hand_is_not_imported_again_and_duplicates_are_reported(self):
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 1, "security_id": 1, "trade_date": "2026-03-02", "trade_time": "10:15", "shares": 10,
                              "price": 100, "fees": 1, "strategy": "long_term"})
        result = self.import_bank_file()  # the same trade from the bank file: the import would see another time and book it twice
        self.assertEqual("skipped", result["rows"][0]["status"])
        self.assertEqual(1, self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
        path = Path(_TMP.name) / "canonical.csv"  # the canonical import (unchanged) has no such guard: the reconciliation names the pair
        path.write_text("transaction_date;transaction_type;isin;shares;price;amount;fees;currency\n2026-03-02;BUY;XA0000000011;10;100;1000;1;EUR\n", encoding="utf-8")
        plan = ti.build_import_plan(self.conn, path, adapter=ti.CANONICAL_ADAPTER, options=ti.ImportOptions(portfolio_id=1))
        ti.apply_import_plan(self.conn, plan, expected_plan_token=plan.plan_token, include_historical=True)
        (pair,) = br.reconcile(self.conn, 1, [])["duplicates"]
        self.assertEqual(2, len(pair["transaction_ids"]))

    def test_a_sale_from_a_file_gets_the_same_realized_result_as_a_manual_sale(self):
        global BANK
        mt.create(self.conn, {"transaction_type": "BUY", "portfolio_id": 2, "security_id": 1, "trade_date": "2026-02-02", "shares": 10, "price": 90,
                              "fees": 1, "strategy": "long_term"})
        bank, BANK = BANK, BANK + "05.03.2026;Verkauf;XA0000000011;8;110,00;880,00;1,00;EUR\n".encode()
        try:
            result = self.import_bank_file()  # buy 10 x 100 + 1, then sell 8 x 110 - 1 at the average cost 100.10 of depot 1 (the buy in depot 2 does not count)
        finally:
            BANK = bank
        self.assertEqual("78.20", result["canonical"][1]["realized_gain"])  # 880 - 1 - 8 x 100.10, as a manual sale would give
        self.assertEqual((2.0, 200.2, 78.2), self.position(1, 1))
        self.assertEqual((10.0, 901.0, 0.0), self.position(2, 1))


if __name__ == "__main__":
    unittest.main()
