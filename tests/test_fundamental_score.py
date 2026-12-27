# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The separate fundamental score of ``tools/trading/fundamental_score.py``.  Synthetic values only, no network, no LLM."""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import fundamental_score as fs  # noqa: E402
import trading_analytics  # noqa: E402
import valuation_metrics  # noqa: E402
import watchlist_view  # noqa: E402


def _healthy(**overrides) -> fs.FundamentalInputs:
    """A complete, unremarkable company (every metric present)."""
    values = dict(pe_ttm=20.0, ev_ebitda=12.0, enterprise_value=1100.0, fcf_yield_pct=5.0, free_cash_flow_ttm=50.0, net_income_ttm=50.0,
                  ebitda_ttm=100.0, total_debt=200.0, cash=100.0, total_equity=400.0, growth_revenue=110.0, growth_revenue_prior=100.0,
                  growth_net_income=55.0, growth_net_income_prior=50.0)
    values.update(overrides)
    return fs.FundamentalInputs(**values)


class FundamentalScoreTest(unittest.TestCase):
    def test_base_effect_is_capped_and_flagged(self):
        """+150 % revenue: score uses +30 %, the raw rate stays visible, BASE_EFFECT is set; a near-zero prior profit is flagged too."""
        result = fs.fundamental_score(_healthy(growth_revenue=250.0, growth_revenue_prior=100.0, growth_net_income=5.0, growth_net_income_prior=0.5))
        growth = result["components"]["growth"]["metrics"]
        self.assertEqual(growth["revenue_growth"]["raw_pct"], 150.0)
        self.assertEqual(growth["revenue_growth"]["value"], 30.0)
        self.assertEqual(growth["revenue_growth"]["score"], 100.0)
        self.assertEqual(growth["earnings_growth"]["note"], "BASE_EFFECT")  # prior margin 0.5 % of revenue
        self.assertTrue(any(n.startswith("BASE_EFFECT: revenue_growth") for n in result["notes"]))

    def test_prior_year_loss_gives_no_rate(self):
        """A prior-year loss yields no percentage: the metric is missing (not 0) and coverage drops."""
        result = fs.fundamental_score(_healthy(growth_net_income=30.0, growth_net_income_prior=-10.0))
        metric = result["components"]["growth"]["metrics"]["earnings_growth"]
        self.assertIsNone(metric["raw_pct"])
        self.assertIsNone(metric["score"])
        self.assertEqual(metric["note"], "PRIOR_LOSS_NO_RATE")
        self.assertEqual(result["coverage_pct"], 87.5)
        self.assertEqual(result["status"], fs.SCORED)

    def test_negative_pe_is_never_cheap(self):
        """A loss scores 0 on P/E (and on FCF conversion nothing is computed); it is not treated as missing or as cheap."""
        result = fs.fundamental_score(_healthy(pe_ttm=None, net_income_ttm=-20.0))
        pe = result["components"]["valuation"]["metrics"]["pe"]
        self.assertEqual(pe["score"], 0.0)
        self.assertEqual(pe["note"], "NEGATIVE_EARNINGS")
        self.assertEqual(fs.fundamental_score(_healthy(pe_ttm=-15.0))["components"]["valuation"]["metrics"]["pe"]["score"], 0.0)

    def test_financial_model_ignores_fcf_ev_and_net_debt(self):
        """Banks/insurers: P/E, P/B, ROE and growth; cash flow, EV/EBITDA and net debt are not applicable and do not reduce coverage."""
        result = fs.fundamental_score(_healthy(model=fs.FINANCIAL, pb=1.0, total_equity=500.0, fcf_yield_pct=-40.0, ev_ebitda=None))
        self.assertEqual(set(result["components"]), {"valuation", "profitability", "growth"})
        self.assertEqual(result["components"]["profitability"]["metrics"]["roe"]["value"], 10.0)
        self.assertEqual(result["coverage_pct"], 100.0)
        self.assertEqual(result["status"], fs.SCORED)

    def test_missing_values_are_normalised_not_zero(self):
        """Missing metrics leave the score unchanged (normalised weights); below 60 % coverage there is no score."""
        full = fs.fundamental_score(_healthy(ev_ebitda=12.0))
        valuation_only_pe = fs.fundamental_score(_healthy(ev_ebitda=None, enterprise_value=None))
        pe_score = valuation_only_pe["components"]["valuation"]["metrics"]["pe"]["score"]
        self.assertEqual(valuation_only_pe["components"]["valuation"]["score"], pe_score)
        self.assertLess(valuation_only_pe["coverage_pct"], full["coverage_pct"])
        sparse = fs.fundamental_score(fs.FundamentalInputs(pe_ttm=20.0, net_income_ttm=50.0, fcf_yield_pct=5.0))
        self.assertEqual(sparse["status"], fs.DATA_INSUFFICIENT)
        self.assertIsNone(sparse["score"])
        self.assertTrue(sparse["notes"][0].startswith("DATA_INSUFFICIENT"))

    def test_conflict_flags(self):
        scored = lambda score: {"status": fs.SCORED, "score": score}
        self.assertEqual(fs.score_conflict(55.0, scored(35.0)), fs.MOMENTUM_WITHOUT_FUNDAMENTALS)
        self.assertEqual(fs.score_conflict(10.0, scored(65.0)), fs.FUNDAMENTALS_WITHOUT_MOMENTUM)
        self.assertIsNone(fs.score_conflict(30.0, scored(50.0)))
        self.assertIsNone(fs.score_conflict(55.0, {"status": fs.DATA_INSUFFICIENT, "score": None}))

    def test_growth_uses_ttm_not_a_single_quarter(self):
        """Eight quarters: the newest quarter alone grew 100 %, the TTM against the prior-year TTM only 25 %."""
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE fundamentals (id INTEGER PRIMARY KEY, period_end TEXT, period_type TEXT, fiscal_year INTEGER, fiscal_quarter INTEGER,"
                     " source_id INTEGER, currency TEXT, " + ", ".join(f"{m} REAL" for m in valuation_metrics.FLOWS) + ")")
        quarters = [("2025-03-31", 10), ("2025-06-30", 10), ("2025-09-30", 10), ("2025-12-31", 10),
                    ("2026-03-31", 10), ("2026-06-30", 10), ("2026-09-30", 10), ("2026-12-31", 20)]
        for i, (end, revenue) in enumerate(quarters):
            conn.execute("INSERT INTO fundamentals (period_end, period_type, fiscal_year, fiscal_quarter, source_id, currency, revenue, net_income)"
                         " VALUES (?, 'quarterly', ?, ?, 1, 'EUR', ?, ?)", (end, int(end[:4]), i % 4 + 1, revenue, revenue / 10))
        rows = conn.execute("SELECT * FROM fundamentals ORDER BY period_end DESC").fetchall()
        current = valuation_metrics.trailing(list(rows))
        prior, reason = fs.prior_ttm(rows, current)
        self.assertIsNone(reason)
        rate = fs.growth_rate(current.flows["revenue"], prior.flows["revenue"], earnings=False)
        self.assertEqual(rate["raw_pct"], 25.0)
        conn.close()

    def test_momentum_score_and_watchlist_order_unchanged(self):
        """momentum_score keeps its formula, and adding fundamentals changes neither the momentum score nor the watchlist order."""
        score, _ = trading_analytics.momentum_score(110.0, 100.0, 90.0, 4.0, 12.0, -3.0, 60.0, -5.0)
        self.assertEqual(score, 38.0)  # 10 + 10 + 10 + 4 + 10 - 3 + 2 - 5
        rows = [{"security_id": 1, "symbol": "AAA", "status": "WATCH", "priority": 1}, {"security_id": 2, "symbol": "BBB", "status": "WATCH", "priority": 1}]
        ranking = [{"security_id": 1, "score": 10.0, "data_points": 300}, {"security_id": 2, "score": 55.0, "data_points": 300}]
        args = dict(rows=rows, ranking=ranking, decisions=[], engine={}, mi=None)
        before = watchlist_view.build_watchlist(**args)
        after = watchlist_view.build_watchlist(**args, fundamentals={1: {"status": fs.SCORED, "score": 90.0}, 2: {"status": fs.SCORED, "score": 20.0}})
        self.assertEqual([(r["symbol"], r["score"], r["rank"]) for r in before["rows"]], [(r["symbol"], r["score"], r["rank"]) for r in after["rows"]])
        self.assertEqual({r["symbol"]: r["score_conflict"] for r in after["rows"]}, {"BBB": fs.MOMENTUM_WITHOUT_FUNDAMENTALS, "AAA": fs.FUNDAMENTALS_WITHOUT_MOMENTUM})


if __name__ == "__main__":
    unittest.main()
