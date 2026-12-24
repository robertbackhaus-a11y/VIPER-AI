# Planner / actions

## Purpose and background

The **planner** is the engine's action overview. It assesses each position by the rules of its strategy (Long-Term or Swing) and the [depot strategy](depot-strategy.md) and simulates what would then happen to the capital:

1. **Actions on existing positions:** sell (SELL), partially sell (TRIM), top up (ADD), buy (BUY), hold (HOLD).
2. **Capital after the actions:** sale proceeds after estimated tax increase cash.
3. **Entry plan:** watchlist candidates released for a swing entry (PROMOTE) are assessed, ranked and planned with a position size as long as cash, reserve and limits allow.

Everything is a **simulation**: no order, no booking, no strategy change. No language model is involved; the rules are fixed and traceable.

## The screen

![Planner](../images/planner.png)

1. **Status**: planner status, simulation (always "Ja" = yes), orders created (always "Nein" = no), valuation date
2. **Aktionen der Engine** (engine actions): count per action and notes on the quality of the plan
3. **Positionen und Kandidaten** (positions and candidates): each position with strategy, action, holding, action quantity, priority, reasons, plan block, sector and correlation diagnosis
4. **Neu berechnen** (recalculate)

Below: **Geplante Entries** (planned entries), **Zurückgestellte Entries** (deferred entries) and **Entry-Kandidaten (PROMOTE-Bewertung)**. **Eigene Varianten prüfen** (check own variants) opens [Portfolio construction](construction.md).

## Step by step

1. Choose a depot or Gesamt; the planner uses the strategy of this context.
2. Read **Aktionen der Engine**: are there SELL, TRIM, ADD or BUY?
3. In **Positionen und Kandidaten** check the rows with priority P1 to P5. Hovering a reason shows its technical code.
4. Check **Plan-Block**: an entry means a purchase was signalled but is prevented by capital or a limit.
5. Check **Geplante Entries**: security, quantity, amount and which part would come from external capital.
6. Decide yourself. Place an order at your broker and then record the execution in [Transactions](transactions.md).

## Metrics, calculation and data sources

### Actions and priorities

| Priority | Action | Meaning |
|---|---|---|
| P1 | SELL | full sale (stop loss, trend break, swing maximum holding period) |
| P2 | TRIM | partial sale (profit target 1 or 2 of a swing position) |
| P3 | ADD | top-up of a swing position |
| P4 | BUY | purchase |
| P5 | PROMOTE | watchlist candidate released for a swing entry |
| P6 | HOLD | hold |
| P7 | WATCH | watch or insufficient data |

### Swing rules (standard values, configurable per depot)

| Rule | Calculation |
|---|---|
| Stop loss | price ≤ cost × (1 − 15%) → SELL the whole position |
| Profit target 1 | gain ≥ 20% → TRIM 25% of the original quantity (rounded down) |
| Profit target 2 | gain ≥ 25% → TRIM until 75% of the original quantity has been sold in total |
| Remainder | after profit target 2, trend-driven via SMA50/SMA200; full sale after a campaign age of 6 months |
| Top-up | at most 25% of the original quantity, at most 1 top-up |

### Capital and tax estimate

- **Gross proceeds** of a SELL/TRIM = quantity × current EUR price.
- **Estimated tax** = 26.375% (25% capital gains tax + 5.5% solidarity surcharge on it) on the gain against the average cost; losses give €0. Loss pot and tax-free allowance are unknown and not assumed; fees are not considered.
- **Cash after the actions** = cash + net proceeds. Planning uses the conservative view without loss offsetting.
- **Deployable capital** = cash + net proceeds − cash reserve, limited by the free swing capacity.

### Entry check (PROMOTE candidates)

Order of the checks, the first matching status applies:

| Status | Meaning |
|---|---|
| BLOCKED_EXISTING_POSITION | the security is already held |
| BLOCKED_EXISTING_CAMPAIGN | there is already an open swing campaign |
| BLOCKED_BY_DATA | price, technical data or exchange rate missing or stale |
| WAIT_FOR_TRIGGER | momentum score below 20 or trend filter lost |
| BLOCKED_BY_ALLOCATION | swing maximum, cash reserve or less than one whole share |
| BLOCKED_BY_CONCENTRATION | initial position (10%) or single-security limit (20%) exceeded |
| ENTRY_READY | ready for entry |

**Ranking:** entry score = momentum score × data quality. **Position size:** the smallest of initial-position limit, single-security limit, free swing capacity and cash above the reserve, rounded down to whole shares. After each planned entry the state is recalculated; a lower rank never moves into leftover amounts.

**Sector and correlation guard:** the candidate's sector must not exceed the sector limit (standard 30%) after the purchase (BLOCKED_BY_SECTOR_CONCENTRATION). Securities whose daily returns correlate at least 0.70 over up to 250 trading days (at least 120 common days) form a cluster that must also stay within the limit (BLOCKED_BY_CORRELATION). The **single-security limit** applies to the company including its share in held ETFs (effective exposure).

**External funding** (only if allowed by the depot strategy): lifts only the cash and reserve limit. All other limits remain. The required external amount is shown but not booked.

Data sources: positions and costs, prices (Yahoo), ECB rates, cash, strategy assignments and swing campaigns, watchlist, sector map, depot strategy.

## Reading the results

- **Notes under "Aktionen der Engine"** are not errors but name the limits of the plan: "Steuer nur geschätzt" (tax only estimated), "Verlustverrechnung unbekannt" (loss offsetting unknown), "Gebühren nicht berücksichtigt" (fees not considered), "Sektor unbekannt (1)" (one security without sector is not checked against the sector limit), "Effective Exposure nicht beurteilt" (ETF composition missing or older than 120 days; then only the direct single-security limit applies).
- **Begrenzung** (limit) on the [dashboard](dashboard.md) names what ended the entry plan: swing maximum reached, cash reserve reached, capital exhausted, all candidates planned, or no entry planned.
- **Gesamt** plans with the composed depot strategy. For a decision per depot choose a single depot.
- **An action is not investment advice** but the result of fixed rules applied to your data.

## Example

Total view of the demo data: "SELL 1 · TRIM 0 · ADD 0 · BUY 0 · HOLD 7". The row **KBM** (Kupferberg Minen, swing, depot Wachstum) shows SELL with priority P1, holding 400, action quantity 400, reason "Bestehende Position, Stop unterschritten" (existing position, stop breached): the price of €4.61 is 51% below the cost of €9.49, far below the Wachstum depot's stop loss (12%).

Simulated proceeds: 400 × €4.61 = €1,844 gross. Because this is a loss, the estimated tax is €0. The depot's cash would rise by €1,844. Once you have sold at your broker, record the execution in [Transactions](transactions.md); after "Neu berechnen" the action disappears.

## How it works with other functions

- Rules and limits: [Depot strategy](depot-strategy.md).
- Candidates: [Watchlist](watchlist.md).
- Your own buy and sell variants: [Portfolio construction](construction.md).
- One security in detail: [Intelligence](intelligence.md), [Decision support](decision-support.md).
- Summary: [Dashboard](dashboard.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Planner status "nicht verfügbar" | engine error or missing data | read the notes, check [Tasks](tasks.md) |
| Many "BLOCKED_BY_DATA" | prices older than 5 days or fewer than 200 price days | run the market data task; new securities need history |
| No entry despite cash | reserve, swing maximum or limit | read the limit and plan block; check the [depot strategy](depot-strategy.md) |
| Swing position without TP/stop | no open swing campaign | set the strategy to Swing again in [Portfolio](portfolio.md) or create a campaign |
| Tax differs | estimate without loss pot, FIFO and allowance | expected; the broker's contract note is authoritative |

Not modelled: fees, FIFO tax lots, loss pot, tax-free allowance, currency effects in the correlation.
