# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Dashboard strategy allocation (v1.13.1): display-only shares of the VALUED depot value, Tactical as its own strategy,
missing valuations and missing assignments counted separately, the strict planner fields unchanged."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import analysis_engine  # noqa: E402
from tests.test_portfolio_risk_contributions import _LAST_DAY, _alternating, _db  # noqa: E402


class DisplayAllocationTest(unittest.TestCase):
    def test_unknown_tactical_and_unvalued_positions(self):
        conn = _db({1: _alternating(), 2: _alternating(), 3: _alternating(), 4: _alternating()})
        self.addCleanup(conn.close)
        for sid, strategy in ((1, "swing"), (2, "tactical")):  # S3 has no assignment at all
            conn.execute("INSERT INTO strategy_assignment (security_id, strategy_type, effective_from) VALUES (?, ?, '2000-01-01')",
                         (sid, strategy))
        conn.execute("INSERT INTO strategy_assignment (security_id, strategy_type, effective_from) VALUES (4, 'long_term', '2000-01-01')")
        # S4 is quoted in a currency without any FX rate: it has no EUR valuation
        conn.execute("UPDATE security SET currency='XTS' WHERE id=4")
        conn.execute("UPDATE positions SET currency='XTS' WHERE security_id=4")
        conn.execute("UPDATE market_snapshot SET currency='XTS' WHERE security_id=4")
        conn.commit()
        context = analysis_engine.build_portfolio_context(as_of=_LAST_DAY, connection=conn)

        self.assertEqual(context.display_unvalued_positions, 1)
        self.assertEqual(context.display_unassigned_positions, 1)
        self.assertAlmostEqual(context.display_base_value, 30_000.0)  # S1-S3: 100 shares at 100 EUR each
        self.assertAlmostEqual(context.display_swing_weight_pct, 100 / 3)
        self.assertAlmostEqual(context.display_tactical_weight_pct, 100 / 3)
        self.assertAlmostEqual(context.display_unassigned_weight_pct, 100 / 3)
        self.assertAlmostEqual(context.display_long_term_weight_pct, 0.0)  # S4 is long-term but not valued
        # the strict fields the planner uses stay unavailable
        self.assertIsNone(context.swing_weight_pct)
        self.assertIsNone(context.long_term_weight_pct)


if __name__ == "__main__":
    unittest.main()
