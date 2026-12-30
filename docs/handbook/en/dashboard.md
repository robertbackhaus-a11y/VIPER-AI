# Dashboard

## Purpose and background

The dashboard is the start page. At a glance it answers: What is the depot worth, what did it cost, what was earned, how has it developed, how is it allocated, and does the engine see a need to act? All figures come from the same valuation that portfolio, planner and review use.

## The screen

![Dashboard](../images/dashboard.png)

1. **Depot switch** (depot or Gesamt)
2. **Help** for this page
3. **Neu berechnen** (recalculate): recalculate the engine now
4. **Key figures**: Depotwert (market value), Investiert/Einstand (cost), Unrealisiert (unrealised), Realisiert (realised), Dividenden netto (net dividends), Cash
5. **Depot- und Kapitalentwicklung**: lines for market value and invested capital
6. **Periods** 1M, 3M, 6M, 1J (1Y), 3J, 5J, MAX with the figures of the period
7. **Allocation** with the tabs Position, Strategie and Sektoren
8. **Status** of database and language model (Ollama, Basalt, OpenAI or Anthropic)

Further down: top/flop today, best and weakest positions, the positions table and the engine block:

![Planner and engine on the dashboard](../images/dashboard-engine.png)

1. **Planner (Simulation, keine Orders)**: number of actions per type, planned and deferred entries, the limiting guard, required external capital
2. **Portfolio laut Engine** (portfolio according to the engine): invested value, swing and long-term share with the target band of the [depot strategy](depot-strategy.md), cash, external funding, allocation notes
3. **Hinweise** (notes): engine warnings (for example "Effective Exposure nicht beurteilt" = effective exposure not assessed)
4. **Positionen**: all open positions with weight, daily change and result

## Step by step

1. Choose the depot or **Gesamt** at the top.
2. Read the key figures. **Herkunft** (origin) next to the realised result explains where the value comes from.
3. Choose a period in the chart. Below it are the change in market value, net inflows, dividends, result excluding flows and the time-weighted return of that period.
4. Check the allocation (tabs Position, Strategie, Sektoren).
5. Scroll to the **Planner** block. If it shows an action (for example "SELL 1"), open the [planner](planner.md) for details.
6. After new transactions or prices: **Neu berechnen**.

## Metrics, calculation and data sources

| Figure | Calculation |
|---|---|
| Depotwert (market value) | Sum of quantity × last price × ECB rate for every open position. If one valuation is missing, no sum is shown. Daily change: change against the previous day. |
| Investiert (cost) | Cost basis of open positions using the average-cost method (purchase amount + costs; reduced proportionally on partial sales) |
| Unrealisiert | Market value minus cost, absolute and in percent |
| Realisiert (gespeichert) | Sum of stored realised results of all positions (proceeds minus proportional cost minus fees, before tax) |
| Dividenden netto | Dividends less withheld taxes and fees |
| Cash | last recorded cash balance of the depot (Gesamt: sum), with its date |
| Nettozuflüsse (net inflows) | Buys (amount + fees + taxes) minus sells (amount − fees − taxes) in the period |
| Ergebnis ohne Zuflüsse (result excluding flows) | Change in market value − net inflows + dividends |
| Rendite (zeitgewichtet) | Daily returns (value − net inflow + dividends) / previous day's value − 1, chained over the period |

**History:** Transactions are replayed day by day. A day's value is quantity × closing price × ECB rate of that day. If a held position has no price or no ECB rate at most 5 days old on a day, that day has no value (gap in the chart). MAX starts at the first fully valued day. Sources: prices from Yahoo Finance, exchange rates from the ECB, transactions from import and manual entry.

## Reading the results

- **Market value and return are different figures.** A rising market value can come from deposits alone; the time-weighted return removes inflows and outflows.
- **"nicht berechenbar"** (not computable) for the return means at least one day in the period lacks a complete value. Nothing is estimated.
- **Allocation by strategy** shows long-term, swing, tactical and "Not assigned" as shares of the valued portfolio value, that is of the positions with an EUR valuation. Below the chart are the basis and two separate notes: how many positions have no EUR valuation (they are not in the chart) and how many lack a valid strategy assignment (they appear as "Not assigned" and are never guessed). If a share is outside the depot strategy's target band, an allocation note appears in "Portfolio laut Engine". This display is presentation only: planner, construction, monitoring and risk analysis stay strict and report the allocation as unavailable while valuation or assignment is incomplete.
- **The planner block is a simulation.** "SELL 1" means the engine would, by its rules, sell one position completely. No order is created.
- **"Externes Kapital für den Plan: nicht nötig"** means all planned purchases fit into the cash above the reserve.

## Example

In the total view of the demo data the market value is €54,273 against a cost of €53,576, so unrealised +€696 (+1.3%). The MAX period shows +€45,181 change in market value, of which +€45,123 are net inflows: the growth comes almost entirely from deposits. With €2,085 dividends the result excluding flows is +€2,143. The time-weighted return is nevertheless −2.03%, because early investments lost value and large amounts were added later with gains.

The planner block reports "SELL 1 · HOLD 7": the swing position Kupferberg Minen (KBM) is 51% below its cost and therefore below the depot strategy's stop loss.

## How it works with other functions

- Figures and positions: as in [Portfolio](portfolio.md).
- Planner block: summary of the [planner](planner.md).
- Target bands and reserve: from the [depot strategy](depot-strategy.md).
- Allocation sectors: from [Sectors](sectors.md) and [Master data](masterdata.md).
- New bookings from [Transactions](transactions.md) appear after "Neu berechnen".

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Market value missing | A position lacks a current price or exchange rate | [Tasks](tasks.md): check market data/FX; [Master data](masterdata.md): check the Yahoo symbol |
| Gap in the chart | Prices of a held position are missing on those days | Re-fetch the price history in master data |
| Cash outdated | No new cash balance recorded | Use "adjust cash" on manual transactions |
| Planner shows old values | Cached result (up to 60 s) | **Neu berechnen** |
| Realised differs from the broker | Broker uses FIFO, VIPER-AI average cost | Expected; see the [glossary](glossary.md) |
