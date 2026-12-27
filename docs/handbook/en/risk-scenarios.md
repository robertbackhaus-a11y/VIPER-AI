# Risk & Scenarios

## Purpose and background

**Risiko & Szenarien** (Risk & Scenarios) answers four questions about the chosen depot or the consolidated portfolio: How much does the depot value fluctuate? How deep was the largest decline and how long did the recovery take? How much does each position contribute to the risk, independently of its capital weight? And what would a defined shock on the market, a sector, a single security or a currency do, by calculation?

Every figure comes from the stored transactions, prices and ECB rates and from the existing modules (depot history, correlations, ETF look-through, portfolio construction, depot strategy). There is no overall risk score, no VaR and no Monte Carlo simulation.

> **Simulation, not a forecast.** Stress scenarios and the historical calculation on today's holdings change no holdings, transactions or cash values. VIPER-AI places no orders.

## The screen

![Risk & Scenarios](../images/risk-scenarios.png)

1. **Header**: depot or total (selection in the top bar), valuation date, base currency
2. **Metrics**: invested market value, annualised volatility, maximum drawdown, non-EUR share, largest single position, standing against the depot strategy
3. **Volatilität** (volatility) and **Maximaler Drawdown und Erholung** (maximum drawdown and recovery) with their calculation basis
4. **Risikobeiträge je Position** (risk contribution per position), below it by **Sektor** and by **Strategie**
5. **Konzentration** (concentration), **Währungsexposure** (currency exposure), **Abweichungen von der Depotstrategie** (deviations from the depot strategy)
6. **Eigene Szenarien und freier Zeitraum**: input for own shocks and a historical date range
7. **Stressszenarien im Vergleich** (scenario comparison), **Wirkung je Position** (effect per position), **Verschiebung der Aufteilung** (allocation shift), **Neue Befunde gegen die Depotstrategie** (new findings)
8. **Historische Stressphasen** (historical stress phases) with the collapsible **Datenabdeckung je Phase und Position** (data coverage)
9. **Hinweise und Datenlücken** (notes and data gaps)

## Step by step

1. Choose a depot or the total.
2. Read the metrics: volatility and drawdown show how the depot has fluctuated so far.
3. **Risikobeiträge**: look for positions whose risk contribution is well above their capital weight (column **Gewicht vs. Risiko**, highlighted from 1.5 times).
4. Read the **scenario comparison**. The five presets are always included.
5. Add an own scenario: enter a name, a market shock, a sector with a shock, a single security with a shock and/or a currency with a shock, then **Szenario hinzufügen**. Several own scenarios are compared side by side; **Eigene Szenarien entfernen** resets them.
6. For an own historical range, choose start and end, then **Zeitraum auswerten**. It appears as **Freier Zeitraum** among the stress phases.
7. Own scenarios and the range are kept in the page address; a bookmark keeps them.

## Metrics, calculation and data sources

**Invested market value**: market value of the open positions in EUR, without cash. Scenarios refer to this value.

**Annualised volatility**: from the daily returns of the depot value on trading days (days on which a price is stored for a held security), over the last 60 return days:

```
r_t   = (V_t − flow_t + dividend_t) / V_(t−1) − 1
σ_ann = standard deviation(r_t) × √252
```

Purchases, sales and dividends between two trading days are taken out, so a sale is not a loss. When the flow of a day is unknown (for example a missing ECB rate), that day gives no return. With fewer than 60 return days the metric stays empty.

**Maximum drawdown**: on the flow-adjusted value index (start 100, carried forward with r_t) of the last 252 trading days:

```
drawdown_t = index_t / highest level up to t − 1
```

Shown are depth, peak and trough date, days peak → trough and trough → recovery. If the earlier peak has not been reached again, the page says **noch nicht erholt** (not yet recovered).

**Risk contribution per position**: the position's share of the depot variance:

```
cov_ij = ρ_ij × σ_i × σ_j
σ_p²   = Σ_i Σ_j w_i × w_j × cov_ij
RC_i   = w_i × (cov × w)_i / σ_p²        (all RC_i add up to 100 %)
marginal_i = (cov × w)_i / σ_p           (percentage points of depot volatility per percentage point of weight)
```

`w_i` is the weight within the positions that can be calculated, `σ_i` the annualised volatility of the position **in its trading currency** (without the exchange-rate effect), `ρ_ij` the correlation of the stored price series. Positions without price history or with missing correlation pairs are left out and named under **Hinweise**, together with the share of the market value covered. Sector and strategy add up the contributions of their positions; **Differenz** is risk contribution minus capital weight in percentage points.

**Concentration**: largest positions, companies including ETF holdings, and sectors, as in [Portfolio construction](construction.md).

**Currency exposure**: market value per **quote currency** of the position, with the ECB rate used and its date. A position without a current ECB rate is named.

**Stress scenarios**: a shock on today's market value of every position:

```
price factor = (1 + market %) × (1 + sector %) × (1 + single security %)
value after  = value today × price factor × (1 + currency %)
```

- The market shock hits every position, the sector shock the positions of the chosen sector, the single-security shock the chosen security, the currency shock every position quoted in that currency.
- **ETFs** are shocked through their constituents (look-through): `ETF factor = 1 + Σ share_k × (price factor_k − 1)`. A constituent counts once, even if it appears in several sector labels. Without look-through data only the market shock applies; the column **Methode** says how a position was calculated (direkt = direct, Look-through, ETF als Block = ETF as a block).
- Percentages from −99 to +500. At most 12 scenarios at a time.
- Per scenario: value after, change in € and %, effect per position with weight before → after, shifts of strategy and sector shares from 0.1 percentage points, and the findings against the [depot strategy](depot-strategy.md) that only arise in the scenario.

Presets: whole equity market −20 %, technology sector −30 % (semiconductors, hardware, software and the GICS sector Information Technology of ETF constituents), single security NVDA −40 %, USD −10 % against EUR, and the combination of market, tech and USD.

**Historical stress phases**: financial crisis 2008, Covid crash 2020, rate turn 2022 and the free range. Two separate views:

- **(a) Actual depot development**: the depot of that time from the transactions and stored prices, time-weighted return (TWR) and largest decline in the range. If the depot held nothing then, the reason is shown.
- **(b) Today's holdings with the returns of that time**: the price change of each position in the range, applied to its value today. A position counts only if its price series reaches the start of the range (at most 5 days later) and, for a foreign currency, an ECB rate exists. If the series only starts inside the range it is named as **Teilfenster** (partial window) and not used; the change then refers to the covered share of today's value.

**Rekonstruierbar** (reconstructable): vollständig (all positions covered), teilweise (partly), nicht rekonstruierbar (none).

## Reading the results

- A high risk contribution at a small weight means the position fluctuates strongly or moves together with others. That is a finding, not a recommendation.
- Position volatility is calculated in the trading currency; the currency risk is shown by **Währungsexposure** and the currency scenarios.
- Scenarios show a calculation, not a probability.
- View (b) of a historical phase is counterfactual: today's holdings did not exist like this at the time. Views (a) and (b) are never combined.

## Example

Two positions of 10,000 € each: A is quoted in EUR, B in USD. Own scenario "market −10 %, USD −10 %":

| Position | Value today | Factor | Value after | Change |
| --- | ---: | ---: | ---: | ---: |
| A | 10,000 € | 0.90 | 9,000 € | −1,000 € |
| B | 10,000 € | 0.90 × 0.90 = 0.81 | 8,100 € | −1,900 € |
| Depot | 20,000 € | | 17,100 € | −2,900 € (−14.5 %) |

Risk contribution at equal weight (50 % each), σ_A = 20 %, σ_B = 40 %, ρ = 0.5: cov_AB = 0.5 × 0.2 × 0.4 = 0.04; σ_p² = 0.25 × 0.04 + 0.25 × 0.16 + 2 × 0.25 × 0.04 = 0.07, σ_p = 26.5 %. RC_A = 0.5 × (0.5 × 0.04 + 0.5 × 0.04) / 0.07 = 28.6 %, RC_B = 71.4 %. With half of the capital, B carries almost three quarters of the risk.

ETF look-through: an ETF of 10,000 € with 25 % constituents from Information Technology. Scenario "technology sector −30 %": ETF factor = 1 + 0.25 × (0.70 − 1) = 0.925, change −750 €.

## How it works with other functions

- [Depot strategy](depot-strategy.md): limits and corridors against which holdings and scenarios are checked.
- [Portfolio construction](construction.md): concentration and what-if for planned changes.
- [Intelligence](intelligence.md): the analysis of a position receives the risk context (depot volatility, drawdown, weight and risk contribution of the position, largest risk drivers, non-EUR share). The overview shows the metrics of this page.
- [Chat](chat.md): the tool `get_risk_scenarios` returns the same figures in compact form; own scenarios and a free range can be passed as parameters.

## Limitations, common errors and fixes

| Observation | Cause and fix |
| --- | --- |
| Volatility or drawdown empty | too few valued trading days; refresh prices or wait |
| Risk contributions refer to part of the value only | positions without price history or correlation; named under **Hinweise** |
| An ETF does not react to a sector shock | no look-through data for the ETF (method "ETF als Block"); refresh the ETF data |
| Phase "nicht rekonstruierbar" | no stored prices for the range; VIPER-AI does not replace missing history |
| Position marked "Teilfenster" | the price series starts inside the range and is not used |
| Sector missing from the selection | the selection holds only the sectors of the holdings and of the ETF constituents |

Volatility and drawdown describe the past. No Monte Carlo simulation, no VaR, no order execution.
