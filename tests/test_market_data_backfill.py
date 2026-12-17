# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The history range of ``tools/trading/Backfill-TradingMarketData.py``: a first transaction on a day without trading is valued with the last
close before it, so that close must be fetched.  In-memory database, no network."""

from __future__ import annotations

import collections
import contextlib
import importlib.util
import io
import os
import sqlite3
import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

TRADING = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading")
sys.path.insert(0, TRADING)

_spec = importlib.util.spec_from_file_location("market_data_backfill", os.path.join(TRADING, "Backfill-TradingMarketData.py"))
backfill = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backfill)

# Friday, then Tuesday: Monday 2025-02-17 was a US market holiday
BARS = {"2025-02-14": 23.60, "2025-02-18": 27.39}


def _chart(symbol, range_value="5d", period1=None):
    stamps = {day: int(datetime.fromisoformat(day + "T14:30:00").replace(tzinfo=timezone.utc).timestamp()) for day in BARS}
    days = [day for day in BARS if period1 is None or stamps[day] >= period1]
    return {"meta": {"currency": "USD"}, "timestamp": [stamps[day] for day in days],
            "indicators": {"quote": [{"close": [BARS[day] for day in days]}]}}


class FirstTransactionOnNonTradingDayTest(unittest.TestCase):
    def test_last_close_before_the_first_transaction_is_stored(self):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(conn.close)
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE transactions (security_id INTEGER, transaction_date TEXT);
            CREATE TABLE market_data (security_id INTEGER, trade_date TEXT, open REAL, high REAL, low REAL, close REAL, adjusted_close REAL,
                                      volume REAL, currency TEXT, source_id INTEGER, fetched_at TEXT, UNIQUE (security_id, trade_date, source_id));
            INSERT INTO transactions VALUES (1, '2025-02-17T09:00:00.000Z');
        """)
        with mock.patch.multiple(backfill, yahoo_chart=_chart, resolve_yahoo_symbol=lambda *a: ("INTC", True),
                                 get_existing_source_symbol=lambda *a: "INTC", series_mismatch=lambda *a: None,
                                 store_snapshot=lambda *a: None, REQUEST_DELAY_SECONDS=0), \
                mock.patch.object(backfill.security_master_edit, "fill_from_listing", return_value={"status": "OK", "changes": [], "skipped": []}), \
                contextlib.redirect_stdout(io.StringIO()):
            status, _ = backfill.import_security(conn, {"id": 1}, 2, collections.defaultdict(float))
        self.assertEqual("OK", status)
        self.assertEqual(list(BARS.items()), [tuple(r) for r in conn.execute("SELECT trade_date, close FROM market_data ORDER BY trade_date")])


if __name__ == "__main__":
    unittest.main()
