# Portfolio construction

## Purpose and background

**Portfolio-Konstruktion** answers two questions: How is the depot composed today, measured against its [depot strategy](depot-strategy.md)? And what would change if I buy, sell or move cash? It uses the same planning logic as the [planner](planner.md) (sector, correlation, single-security and capital rules, tax estimate) but proposes nothing itself: it computes your own variants.

## The screen

![Composition](../images/construction.png)

1. **Header** with depot, date and note "Simulation: keine Order, keine Buchung, keine Rangfolge" (no order, no booking, no ranking)
2. **Befunde** (findings): each exceeded limit with value and limit
3. **Konzentration** (concentration): largest position, largest 5 and 10 positions, largest company including ETFs, single-security limit

Above the findings: invested, cash (with share and reserve), long-term and swing (with target band). Below: sectors, largest companies, correlation clusters, ETF overlap, and quality and valuation per position.

![What-if](../images/construction-whatif.png)

1. **Was-wäre-wenn** (what-if): up to three variants with up to ten changes each
2. **Änderung hinzufügen** (add change): buy (amount or shares), sell (amount, shares or whole position), cash + or −
3. **Variante hinzufügen** (add variant)
4. **Varianten vergleichen** (compare variants)

## Step by step

1. Choose a depot (or Gesamt).
2. Read the **findings**: which limit is exceeded today?
3. Under **Was-wäre-wenn** name a variant and add changes, for example "sell VCHP 40 shares".
4. Optionally create a second and third variant, for example "sell VCHP 40 shares + buy ABP €1,500".
5. **Varianten vergleichen**. For each variant you get the figures next to today's state, the applied changes with the planner's checks, new and resolved findings, and the sector shift.
6. If you like a variant, execute it at your broker and record the executions in [Transactions](transactions.md).

## Metrics, calculation and data sources

| Figure | Calculation |
|---|---|
| Investiert (invested) | market value of open positions |
| Cash, share | depot cash; share = cash / (invested + cash) |
| Long-term, swing | share of invested value, target band from the depot strategy |
| Largest position / company | highest weight direct or including ETF share |
| Sectors | share per sector, of which via ETFs, status against the sector limit |
| Correlation clusters | positions with correlation ≥ threshold (standard 0.70, at least 120 common days) and their combined weight |
| ETF overlap | sum of the smaller weights of common companies per ETF pair |
| Quality and valuation | data status, P/E (TTM), FCF yield, operating margin per position |

Variants: purchases in whole shares at the current EUR price; sales net of the planner's tax estimate (26.375% on gains against average cost). Each purchase is checked against the planner's sector, correlation and capital rules; a breached rule is a **finding, not a block**.

## Reading the results

- **Finding ≠ recommendation.** "Swing-Anteil über dem Zielband" (swing share above the band) describes the state; whether and how you react is your decision.
- **Basis "not_applicable"** in concentration: there are no ETFs with holdings in the depot, so the effective view is not needed.
- **New and resolved findings** in the comparison show which limits a variant resolves or newly breaches.
- **A sale does not reduce tax automatically:** a sale at a gain reduces the cash inflow by the estimated tax.

## Example

Depot Wachstum: invested €12,396, cash €9,200 (reserve €3,000), long-term 31.5% (band 60–80%), swing 68.5% (band 20–40%). Findings: Semiconductors 53.6% above the sector limit of 30%, Voltchip 53.6% above the single-security limit of 30%, swing above and long-term below the band.

Variant "halve VCHP": sell 40 of 80 shares at about €83.04 (USD 98.35) = about €3,322 gross. The gain against the average cost of €74.22 is about €353, the estimated tax about €93. Afterwards VCHP falls to about 37% of the invested value; the sector and single-security findings remain but are smaller. Only with an additional purchase of a long-term position (for example ABP) does the long-term share also approach its band.

## How it works with other functions

- Limits and target bands: [Depot strategy](depot-strategy.md).
- Same rules as in the [planner](planner.md) ("Eigene Varianten prüfen" leads here).
- "Kauf als Szenario prüfen" from [Decision support](decision-support.md).
- Sectors in detail: [Sectors](sectors.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Purchase not possible | no current EUR price | check market data/FX |
| Sale larger than holding | more shares than held | correct the quantity or use "whole position" |
| Correlation "without sufficient history" | fewer than 120 common price days | expected for young positions |
| Tax differs later | estimate without loss pot and allowance | the broker's contract note is authoritative |

No ranking of variants and no order.
