# Decision support

## Purpose and background

Before a long-term investment decision you want to lay several candidates side by side objectively. **Entscheidungsunterstützung** (decision support) compares two to five securities of your choice in four separate dimensions:

1. **Company quality** (growth, margins, balance sheet, cash conversion)
2. **Valuation** (multiples and their history)
3. **Portfolio fit** (weight, strategy, corridors and limits of the [depot strategy](depot-strategy.md))
4. **Existing engine action**

Deliberately there is **no overall score, no ranking, no new recommendation and no position size**. The page does not condense; it presents the existing facts so that you can weigh them yourself.

## The screen

![Comparison](../images/decision-support.png)

1. **Wertpapiere vergleichen** (compare securities)
2. **Selection** (Ctrl/Shift for several; the order of selection is kept)
3. **Vergleich anzeigen** (show comparison)
4. **Unternehmensqualität** (company quality): data status and reporting period per security
5. **Engine-Aktion** with confidence

![Detail per security](../images/decision-support-detail.png)

1. **Unternehmensqualität** with all metrics and source
2. **Bewertung** (valuation) with multiples and price date
3. **Portfolio-Eignung** (portfolio fit): held, strategy, market value, depot weight, long-term share, allocation status, guardrails, sector/correlation
4. **Kauf als Szenario prüfen** (check purchase as a scenario): opens [Portfolio construction](construction.md) with this purchase
5. **Bestehende Engine-Aktion** (existing engine action) with reasoning

## Step by step

1. Choose a depot (portfolio fit applies to this depot and its strategy).
2. Select two to five securities.
3. **Vergleich anzeigen**. The overview table shows the status per dimension.
4. Read the detail cards per security.
5. For a concrete purchase amount use **Kauf als Szenario prüfen**: there you see which limits the purchase would touch.

## Metrics, calculation and data sources

| Dimension | Metrics | Source |
|---|---|---|
| Company quality | revenue and earnings growth (year on year), gross, operating, net and FCF margin, net debt, cash conversion, return on equity, share count and its change, trend findings | SEC EDGAR or investor-relations reports, latest period |
| Valuation | P/E, P/S, P/B, EV/revenue, EV/EBITDA, P/FCF, FCF yield; historical dates | own calculation from price and TTM fundamentals |
| Portfolio fit | depot weight, strategy, long-term share, allocation status against the corridors, guardrails, sector/correlation check | depot, [depot strategy](depot-strategy.md) |
| Engine action | action, confidence, reasoning | [Planner](planner.md) |

**Data status** per dimension: available, partial, insufficient, unavailable, stale, not_applicable (for example fundamentals of an ETF).

## Reading the results

- **Separate columns:** a good valuation does not offset weak quality, and vice versa. The page does not net anything.
- **Guardrails "WITHIN_TARGET_RANGE":** the depot's shares are within the corridors. Other codes (for example SWING_ALLOCATION_ABOVE_MAX) name the breached limit.
- **Sector/correlation "NOT_ASSESSED":** without a purchase amount no sector or correlation projection is computed. Use the scenario for that.
- **Engine confidence** (0 to 1): data quality of the engine assessment, not the probability of a price rise.

## Example

Comparing ABP, SLSW and VCHP in Gesamt: all three have quality and valuation "available" (period 30 September 2026), the engine reports HOLD for all. Alpenblick Pharma (ABP) shows a 71% gross margin, net cash, P/E 16.2 and 5.5% FCF yield; depot weight 13.5%, guardrails within the band. Voltchip (VCHP) has the higher growth (31%) and the lower P/E (14.2) but is a swing position with a high weight in depot Wachstum. Whether a top-up of ABP fits, you check with **Kauf als Szenario prüfen**.

## How it works with other functions

- Scenarios: [Portfolio construction](construction.md).
- Theses in words: [Intelligence](intelligence.md).
- Keeping fundamentals current: [Tasks](tasks.md), [Master data](masterdata.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| "Vergleich anzeigen" without result | fewer than two or more than five selected | adjust the selection |
| Quality "unavailable" | no fundamentals | add the SEC CIK in [Master data](masterdata.md), fundamentals task |
| Valuation "stale" | price or report outdated | refresh market data or fundamentals |
| ETF without quality | not_applicable | expected |
