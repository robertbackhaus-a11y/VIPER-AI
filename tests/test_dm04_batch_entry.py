# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.10.0 DM04: several transactions or opening holdings from the table of the transaction page.

Every row runs through the path of one manual entry (``manual_transactions.create``); the check books them all on a copy, a write books all or
nothing, always into the depot of the batch.
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "trading"))
sys.path.insert(0, str(ROOT))

import manual_transactions as mt  # noqa: E402
from tests.test_dm02_capital_web import migrated_schema  # noqa: E402

_TMP = tempfile.TemporaryDirectory(prefix="viper-dm04-")
ROWS = [
    {"transaction_type": "Kauf", "trade_date": "02.03.2026", "isin": "XA0000000031", "name": "Demo CCC", "shares": "10", "price": "123,45", "fees": "1,00",
     "strategy": "Long-Term"},
    {"transaction_type": "Verkauf", "trade_date": "2026-03-09", "isin": "XA0000000031", "shares": "4", "price": "130,00", "fees": "1,00", "taxes": "3,50"},
    {"transaction_type": "Dividende", "trade_date": "2026-03-10", "isin": "XA0000000031", "gross": "8,40", "taxes": "2,22"},
]


class BatchEntryTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        self.conn = sqlite3.connect(self.db, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("INSERT INTO portfolio(name) VALUES ('Zweitdepot')")
        self.conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (1, 'AAA', 'XA0000000011', 'Demo AAA', 'EUR')")

    def tearDown(self):
        self.conn.close()

    def count(self):
        return self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]

    def test_check_books_on_a_copy_and_later_rows_see_the_earlier_ones(self):
        result = mt.batch(self.conn, ROWS, {"portfolio_id": 2})
        self.assertTrue(result["ok"], result["rows"])
        self.assertEqual(0, self.count())  # nothing written
        self.assertEqual([1235.5 - 1.0, 520.0, 8.4], [r["amount"] for r in result["rows"]])  # 10 x 123,45 = 1234.50
        (position,) = result["positions"]
        self.assertEqual((None, 6.0), (position["before"], position["after"]["shares"]))

    def test_write_books_all_rows_into_the_chosen_depot_or_none(self):
        bad = [*ROWS, {"transaction_type": "Verkauf", "trade_date": "2026-03-11", "isin": "XA0000000031", "shares": "50", "price": "1"}]
        result = mt.batch(self.conn, bad, {"portfolio_id": 2}, write=True)
        self.assertEqual((False, False, 1), (result["ok"], result["written"], result["errors"]))
        self.assertIsNotNone(result["rows"][3]["message"])
        self.assertEqual(0, self.count())
        self.assertTrue(mt.batch(self.conn, ROWS, {"portfolio_id": 2}, write=True)["written"])
        self.assertEqual([(2, 3)], [tuple(r) for r in self.conn.execute("SELECT portfolio_id, COUNT(*) FROM transactions GROUP BY portfolio_id")])
        again = mt.batch(self.conn, ROWS, {"portfolio_id": 2}, write=True)  # the same table sent twice
        self.assertEqual((False, 3), (again["written"], again["errors"]))
        self.assertIn("bereits gebucht", again["rows"][0]["message"])
        self.assertEqual(3, self.count())
        for common in ({}, {"portfolio_id": "all"}):
            with self.assertRaises(mt.ManualTransactionError):
                mt.batch(self.conn, ROWS, common)

    def test_opening_row_takes_the_takeover_path_and_ambiguous_numbers_are_errors(self):
        rows = [{"transaction_type": "Anfangsbestand", "trade_date": "2026-03-02", "isin": "XA0000000011", "shares": "100", "price": "42",
                 "original_purchase_date": "15.06.2019", "strategy": "long_term"},
                {"transaction_type": "Kauf", "trade_date": "2026-03-03", "isin": "XA0000000011", "shares": "1", "price": "1.085", "gross": ""}]  # the column says nothing else about its format
        result = mt.batch(self.conn, rows, {"portfolio_id": 1}, write=True)
        self.assertFalse(result["written"])
        self.assertIn("nicht eindeutig", result["rows"][1]["message"])
        result = mt.batch(self.conn, rows[:1], {"portfolio_id": 1}, write=True)
        self.assertTrue(result["written"])
        row = self.conn.execute("SELECT transaction_type, amount, notes FROM transactions").fetchone()
        notes = mt._notes(row["notes"])
        self.assertEqual(("TRANSFERIN", 4200.0, True, "2019-06-15"), (row["transaction_type"], row["amount"], notes["opening_takeover"], notes["original_purchase_date"]))
        strategy = self.conn.execute("SELECT strategy_type FROM strategy_assignment WHERE security_id = 1 AND portfolio_id = 1").fetchone()[0]
        self.assertEqual("long_term", strategy)

    def test_a_failure_on_the_real_database_undoes_the_batch_but_keeps_task_writes(self):
        real = mt.create
        calls = {"real": 0}

        def failing(conn, values):
            if conn is self.conn:
                calls["real"] += 1
                if calls["real"] == 2:
                    conn.execute("INSERT INTO market_data(security_id, trade_date, close) VALUES (1, '2026-12-28', 101.0)")  # a scheduled task meanwhile
                    raise RuntimeError("disk full")
            return real(conn, values)
        with mock.patch.object(mt, "create", failing):
            with self.assertRaises(mt.ManualTransactionError):
                mt.batch(self.conn, ROWS, {"portfolio_id": 2}, write=True)
        self.assertEqual(0, self.count())
        self.assertEqual(0, self.conn.execute("SELECT COUNT(*) FROM portfolio_position WHERE shares > 0").fetchone()[0])
        self.assertEqual(1, self.conn.execute("SELECT COUNT(*) FROM market_data WHERE trade_date = '2026-12-28'").fetchone()[0], "a task's write stays")


if __name__ == "__main__":
    unittest.main()
