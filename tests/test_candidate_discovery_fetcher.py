# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The candidate-discovery history fetcher uses the constants that ``tools/trading/Backfill-TradingMarketData.py``
actually exports.  A renamed or removed constant there used to raise ``AttributeError`` for every symbol of the
universe ("no symbol delivered market data").  No network, no database."""

from __future__ import annotations

import importlib.util
import os
import re
import sys
import unittest
from unittest import mock

TRADING = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading")
sys.path.insert(0, TRADING)


def _load(name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TRADING, file_name))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


backfill = _load("market_data_backfill", "Backfill-TradingMarketData.py")
discover = _load("discover_trading_candidates", "Discover-TradingCandidates.py")

BARS = {"2025-02-14": 23.60, "2025-02-18": 27.39}


class DiscoveryFetcherTest(unittest.TestCase):
    def test_fetcher_requests_history_with_an_existing_market_data_constant(self):
        calls = []

        def yahoo_chart(symbol, range_value, *args, **kwargs):
            calls.append((symbol, range_value))
            return {"meta": {"currency": "USD", "regularMarketPrice": 27.39},
                    "timestamp": [1739533800], "indicators": {"quote": [{"close": [27.39]}]}}

        fetcher = discover.make_yahoo_fetcher(backfill, today="2025-02-18", delay=0.0)
        fetcher.yahoo_chart = yahoo_chart
        with mock.patch.object(backfill, "yahoo_chart", yahoo_chart), \
                mock.patch.object(backfill, "REQUEST_DELAY_SECONDS", 0):
            result = fetcher("MSFT")
        self.assertEqual([("MSFT", backfill.WATCHLIST_HISTORY_RANGE)], calls)
        self.assertEqual(1, fetcher.stats["fetched"])
        self.assertEqual(0, fetcher.stats["failed"])
        self.assertEqual([27.39], [row["close"] for row in result["rows"]])

    def test_market_data_attributes_used_by_discovery_are_exported(self):
        with open(discover.__file__, encoding="utf-8") as handle:
            source = handle.read()
        used = sorted(set(re.findall(r"market_data\.([A-Z][A-Z0-9_]*)", source)))
        self.assertIn("WATCHLIST_HISTORY_RANGE", used)
        self.assertNotIn("HISTORY_RANGE", used)
        for name in used:
            self.assertTrue(hasattr(backfill, name), f"Backfill-TradingMarketData.py no longer exports {name}")


if __name__ == "__main__":
    unittest.main()
