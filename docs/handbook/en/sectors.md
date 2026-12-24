# Sectors

## Purpose and background

Concentration is one of the biggest risks of a private portfolio: several shares of the same industry, or the same company held directly and again in an ETF, often fall together. The **Sektoren** page shows how the depot is spread across sectors, including companies inside ETFs (look-through), and in the tab **Einzelwertrisiko** (single-name risk) how much falls on each individual company. The page is read-only; it changes no limit.

## The screen

![Sectors](../images/sectors.png)

1. **Tabs** Sektoren and **Einzelwertrisiko**
2. **Treemap**: area = market value, colour = daily performance
3. **Überblick** (overview): invested value, direct and via ETF look-through, assigned and unassigned, look-through coverage, sector limit
4. **Sektoren**: exposure per sector with guard status against the sector limit
5. **Positionen und Beiträge** (positions and contributions): each position or ETF contribution with sector and origin

Below is the table **ETF-Look-through** with date and coverage of each ETF.

## Step by step

1. Choose a depot or Gesamt.
2. Scan the treemap: large areas = large weights.
3. In **Sektoren** check the column **Guard / Limit**. "OK (Limit 30 %, frei 12 %)" gives the headroom to the limit.
4. For "Nicht zugeordnet" (unassigned): look up in **Positionen und Beiträge** which position is affected and set its sector in [Master data](masterdata.md) or the [watchlist](watchlist.md).
5. Tab **Einzelwertrisiko**: largest companies direct, via ETFs and effective.

## Metrics, calculation and data sources

| Figure | Calculation |
|---|---|
| Exposure € / % | market value per sector, share of invested value |
| Direct | positions assigned to a sector themselves |
| ETF look-through | an ETF's share per sector by the provider's sector breakdown or holdings |
| ETF single companies | companies in ETFs with a known sector count in that sector |
| Guard / Limit | sector limit of the [depot strategy](depot-strategy.md) (Gesamt: composed); "frei" (free) = limit − share |
| Daily performance | price change in trading currency without currency effect |
| Effective single-name weight | direct position + share of the same company in held ETFs (+ other share classes of the same issuer) |

Sources: the program's sector map plus local assignments, ETF holdings and provider sector breakdowns (ETF data task, Sundays), prices and ECB rates.

## Reading the results

- **The planner's risk guard evaluates only the direct assignment.** The look-through is for transparency.
- **"Nicht zugeordnet"** is not checked against the limit ("nicht bewertet"). A large unassigned share weakens the protection.
- **ETF without holdings** stays an unresolved position (note LOOKTHROUGH_NO_DATA). Then the effective exposure is "not assessed" too.
- **Sector limit 34% in Gesamt**: composed of 35% (Vorsorge) and 30% (Wachstum), weighted by depot value.

## Example

Total view: Financials 16.7%, Healthcare/Pharma 13.1%, Semiconductors 12.2% – all below the limit of 34%. The Weltmarkt Index ETF (31.4%) is unassigned because no holdings are available for it. In depot Wachstum alone, however, Semiconductors stands at 53.6% and thus above its limit of 30%; [Portfolio construction](construction.md) reports a finding there.

## How it works with other functions

- Limits: [Depot strategy](depot-strategy.md).
- Checking new purchases: [Planner](planner.md), [Portfolio construction](construction.md).
- Sector assignment: [Master data](masterdata.md), [Watchlist](watchlist.md).
- ETF data: [Tasks](tasks.md) (ETF data).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| ETF "keine Daten" (no data) | no holdings for this ISIN | check the ETF data task; some providers publish none |
| Look-through stale | holdings older than 120 days | refresh ETF data |
| Sector "Nicht zugeordnet" | symbol not in the sector map | set the sector group in [Master data](masterdata.md) |

The sector map is coarse (14 groups) and static; sub-industries are not distinguished.
