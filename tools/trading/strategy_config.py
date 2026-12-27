# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Explicit, typed configuration for deterministic trading rules.

This module deliberately contains parameters only.  It does not load files,
open a database, or infer rules that have not been defined yet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class SwingStrategyConfig:
    """Known swing-position parameters; undefined rules stay ``None``."""

    horizon_months_min: int = 3
    horizon_months_max: int = 6
    tp1_gain_pct: float = 0.20
    tp1_sell_fraction: float = 0.25
    tp2_gain_pct: float = 0.25
    tp2_sell_fraction: float = 0.50
    remainder_management: str = "momentum_guided"
    # Maximum loss from the immutable campaign reference price. A value of
    # 0.15 means the hard-stop price is 15% below that reference.
    hard_stop_loss_pct: float = 0.15

    # These intentionally have no default trading rule yet.
    entry_rule: Optional[str] = None
    add_rule: Optional[str] = None
    stop_rule: Optional[str] = None
    position_sizing_rule: Optional[str] = None


@dataclass(frozen=True)
class PortfolioTargetConfig:
    """Portfolio allocation ranges; informational until sizing is defined."""

    long_term_min_pct: float = 0.60
    long_term_max_pct: float = 0.70
    swing_min_pct: float = 0.30
    swing_max_pct: float = 0.40

    # Compatibility aliases for the original ETF-focused naming.  The live
    # long-term allocation currently consists of ETF holdings, but the policy
    # is strategy-based rather than inferred from an asset type.
    @property
    def etf_target_min(self) -> float:
        return self.long_term_min_pct

    @property
    def etf_target_max(self) -> float:
        return self.long_term_max_pct

    @property
    def swing_target_min(self) -> float:
        return self.swing_min_pct

    @property
    def swing_target_max(self) -> float:
        return self.swing_max_pct


@dataclass(frozen=True)
class CapitalStateConfig:
    """Capital-state freshness is opt-in; ``None`` means no age threshold."""

    freshness_max_age_days: Optional[int] = None


@dataclass(frozen=True)
class SizingPolicyConfig:
    """Central deterministic policy for position additions in EUR portfolios."""

    max_security_weight: Optional[float] = 0.20
    max_initial_swing_weight: Optional[float] = 0.10
    max_add_pct_of_original: Optional[float] = 0.25
    minimum_cash_reserve: Optional[float] = 10_000.0
    max_add_count: Optional[int] = 1
    whole_share_policy: Optional[str] = "floor"


@dataclass(frozen=True)
class DataQualityConfig:
    """Deterministic data-freshness limits; not a trading rule."""

    market_data_max_age_days: int = 5


@dataclass(frozen=True)
class FXConfig:
    """Currency-normalization parameters, separate from trading rules."""

    portfolio_base_currency: str = "EUR"
    fx_max_age_days: int = 5
    preferred_fx_source: str = "ECB"


@dataclass(frozen=True)
class TaxConfig:
    """German capital-gains tax parameters for the planner's net-proceeds simulation.

    The combined rate applies to the taxable realized gain, never to gross
    proceeds.  The surcharge is a share of the capital gains tax.  Church tax is
    not modelled (the reduced-rate formula for church tax payers is missing), so
    only ``0.0`` is accepted.  Simulation parameters, not tax advice.
    """

    capital_gains_tax_rate: float = 0.25
    solidarity_surcharge_rate: float = 0.055
    church_tax_rate: float = 0.0

    def __post_init__(self) -> None:
        for name in ("capital_gains_tax_rate", "solidarity_surcharge_rate", "church_tax_rate"):
            value = getattr(self, name)
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be within [0, 1]")
        if self.church_tax_rate != 0.0:
            raise ValueError("church tax is not modelled; church_tax_rate must be 0.0")

    @property
    def combined_rate(self) -> float:
        """0.25 * (1 + 0.055) = 26.375 % of the taxable realized gain."""
        return self.capital_gains_tax_rate * (1.0 + self.solidarity_surcharge_rate)


@dataclass(frozen=True)
class DiscoveryConfig:
    """Pre-filter parameters of the read-only watchlist candidate discovery.

    Proposal, not a trading rule: they only keep illiquid or penny-priced stocks
    out of a *suggestion* list.  A median daily traded value of 5 million EUR keeps
    a typical private position far below 1 % of a day's turnover; 5 EUR is the
    usual penny-stock boundary.
    """

    min_price_eur: float = 5.0
    min_median_daily_value_eur: float = 5_000_000.0
    liquidity_window_days: int = 60


@dataclass(frozen=True)
class MarketIntelligenceConfig:
    """Window and freshness of the read-only market intelligence report (proposal, not a trading rule).

    News are time critical: the window keeps one trading week of items and a report older than
    24 hours (one trading day) is flagged ``REPORT_STALE`` by the reader.  The existing
    ``market_data_max_age_days`` (5 days) is a market-data rule and too coarse for news.
    """

    lookback_days: int = 7
    report_max_age_hours: int = 24


@dataclass(frozen=True)
class RiskGuardConfig:
    """Sector and correlation guards of the Portfolio Action Planner (proposal, derived from existing limits and measured data).

    ``max_sector_weight`` (30 % of the invested value) is three full initial Swing positions
    (3 x ``SizingPolicyConfig.max_initial_swing_weight`` of 10 %) and 1.5 x the per-security maximum of 20 %.  The same limit
    applies to a *correlation cluster* (the candidate plus every holding whose daily returns correlate at
    ``correlation_threshold`` or more), so one limit covers both guards.  ``correlation_threshold`` 0.70 is the usual boundary
    of a strong correlation; on the measured universe only about 1 % of all pairs reach it.  Correlations use the last
    ``correlation_window_days`` common daily returns and are only valid with at least ``correlation_min_common_days`` of them
    (about half a year; the standard error of r = 0.7 is then about 0.05).
    """

    max_sector_weight: float = 0.30
    correlation_threshold: float = 0.70
    correlation_window_days: int = 250
    correlation_min_common_days: int = 120

    def __post_init__(self) -> None:
        if not 0.0 < float(self.max_sector_weight) <= 1.0:
            raise ValueError("max_sector_weight must be within (0, 1]")
        if not 0.0 < float(self.correlation_threshold) <= 1.0:
            raise ValueError("correlation_threshold must be within (0, 1]")
        if int(self.correlation_min_common_days) < 20 or int(self.correlation_window_days) < int(self.correlation_min_common_days):
            raise ValueError("correlation_min_common_days must be >= 20 and <= correlation_window_days")


@dataclass(frozen=True)
class RevaluationConfig:
    """IM05: Schwellwerte, ab denen eine Veränderung einen Anlass für eine Neubewertung ist.

    Nur Schwellwerte für die Kennzeichnung - sie entscheiden nicht über einen Kauf oder Verkauf.
    ``fundamental_change_pct`` (10 %) und ``valuation_change_pct`` (10 %) sind relative
    Veränderungen einer Kennzahl gegenüber dem letzten abgeschlossenen Analysestand. 10 % sind die
    übliche Meldeschwelle für Kennzahlenunterschiede, die ein Analyst zur Kenntnis nimmt; sie
    liegen unter den Handelsregeln (``hard_stop_loss_pct`` 15 %, ``max_sector_weight`` 30 %).
    ``event_min_importance`` ist die niedrigste Nachrichten-/Ereigniswichtigkeit, die einen Anlass
    bildet (``MEDIUM``); reine Marktdaten und Kursnotierungen sind per Definition kein Ereignis.
    ``weight_change_pp`` (2 Prozentpunkte) ist eine absolute Gewichtsbewegung einer Position.
    """

    fundamental_change_pct: float = 10.0
    valuation_change_pct: float = 10.0
    event_min_importance: str = "MEDIUM"
    weight_change_pp: float = 2.0

    def __post_init__(self) -> None:
        for name in ("fundamental_change_pct", "valuation_change_pct", "weight_change_pp"):
            if float(getattr(self, name)) < 0.0:
                raise ValueError(f"{name} must not be negative")
        if str(self.event_min_importance).upper() not in ("LOW", "MEDIUM", "HIGH"):
            raise ValueError("event_min_importance must be LOW, MEDIUM or HIGH")


@dataclass(frozen=True)
class FundamentalScoreConfig:
    """Getrennter Fundamental-Score (``fundamental_score.py``): Gewichte, Bänder und Schwellen.

    ALLE Werte sind UNGETESTETE STARTANNAHMEN.  Sie sind weder optimiert noch durch einen Backtest belegt und
    dürfen nicht so verschoben werden, dass bestimmte Aktien oben landen.  Der Score ändert keinen
    ``momentum_score``, keine Einstiegsschwelle, keinen Rang und keine Planner-Aktion; es gibt keinen Gesamtscore.

    Ein Band ``(gut, schlecht)`` bildet linear auf 100 (gut) bis 0 (schlecht) ab und begrenzt außerhalb.
    Die Gewichte je Komponente werden gleichmäßig auf ihre Kennzahlen verteilt; fehlende Kennzahlen zählen nicht
    als 0, sondern werden aus Zähler und Nenner herausgenommen (Abdeckung = vorhandenes / anwendbares Gewicht).
    """

    weights: tuple[tuple[str, float], ...] = (("valuation", 35.0), ("cashflow", 25.0), ("growth", 25.0), ("balance", 15.0))
    # Banken und Versicherer: kein FCF, kein EV/EBITDA, keine Nettoverschuldung; eigene Kennzahlen.
    financial_weights: tuple[tuple[str, float], ...] = (("valuation", 35.0), ("profitability", 25.0), ("growth", 25.0))
    min_coverage_pct: float = 60.0
    # Bewertung: relativ zum Sektor-Median (Verhältnis Wert / Median), sonst absolut.
    sector_relative_band: tuple[float, float] = (0.6, 1.6)
    sector_min_peers: int = 5
    pe_band: tuple[float, float] = (10.0, 35.0)
    ev_ebitda_band: tuple[float, float] = (6.0, 25.0)
    pb_financial_band: tuple[float, float] = (1.0, 3.0)
    # Cashflow und Profitabilität
    fcf_yield_band: tuple[float, float] = (8.0, 0.0)
    fcf_conversion_band: tuple[float, float] = (1.0, 0.5)
    roe_financial_band: tuple[float, float] = (15.0, 5.0)
    # Wachstum (TTM gegen TTM des Vorjahres)
    growth_cap_pct: float = 30.0
    base_effect_pct: float = 100.0
    base_near_zero_margin_pct: float = 1.0  # Vorjahresgewinn unter 1 % des Vorjahresumsatzes = Basis nahe null
    prior_ttm_min_days: int = 330
    prior_ttm_max_days: int = 400
    # Bilanz
    net_debt_ebitda_band: tuple[float, float] = (0.0, 4.0)
    # Widerspruch (Momentum auf seiner eigenen Skala, etwa -90 bis +70; 20 = BUY_SCORE_THRESHOLD)
    conflict_momentum_high: float = 50.0
    conflict_fundamental_low: float = 40.0
    conflict_fundamental_high: float = 60.0
    conflict_momentum_low: float = 20.0

    def __post_init__(self) -> None:
        for name in ("weights", "financial_weights"):
            if any(float(w) < 0.0 for _, w in getattr(self, name)) or sum(float(w) for _, w in getattr(self, name)) <= 0.0:
                raise ValueError(f"{name} must be non-negative and not all zero")
        if not 0.0 <= float(self.min_coverage_pct) <= 100.0:
            raise ValueError("min_coverage_pct must be between 0 and 100")


@dataclass(frozen=True)
class StrategyConfig:
    """Single entry point for all deterministic strategy parameters."""

    swing: SwingStrategyConfig = field(default_factory=SwingStrategyConfig)
    portfolio: PortfolioTargetConfig = field(default_factory=PortfolioTargetConfig)
    capital_state: CapitalStateConfig = field(default_factory=CapitalStateConfig)
    sizing: SizingPolicyConfig = field(default_factory=SizingPolicyConfig)
    data_quality: DataQualityConfig = field(default_factory=DataQualityConfig)
    fx: FXConfig = field(default_factory=FXConfig)
    tax: TaxConfig = field(default_factory=TaxConfig)
    discovery: DiscoveryConfig = field(default_factory=DiscoveryConfig)
    market_intelligence: MarketIntelligenceConfig = field(default_factory=MarketIntelligenceConfig)
    risk: RiskGuardConfig = field(default_factory=RiskGuardConfig)
    revaluation: RevaluationConfig = field(default_factory=RevaluationConfig)
    fundamental_score: FundamentalScoreConfig = field(default_factory=FundamentalScoreConfig)
