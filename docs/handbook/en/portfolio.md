# Portfolio and position

## Purpose and background

The **Portfolio** page lists all open positions of the selected depot (or the total view) with price, value, cost, result, weight and strategy. Clicking a row opens the **position** of a security with price chart, figures and all transactions. Here you also decide whether a security is held in the depot as **Long-Term** (long-term investment) or **Swing** (time-limited position with profit targets and stop loss). This per-security strategy assignment is independent of the [depot strategy](depot-strategy.md), which sets the goals and limits of the whole depot.

## The screen

![Portfolio](../images/portfolio.png)

1. **Header**: number of open positions, valuation date, note "Strategie nur in einem Depot änderbar" (strategy can only be changed in a single depot)
2. **Marktwert** (market value) per position (sortable)
3. **Anteil** (weight) of the depot's invested value
4. **Strategie** of the security in this depot (Long-Term, Swing; in Gesamt "Mixed" if the depots differ)
5. **Bewertung** (valuation): "OK" or the reason a value cannot be valued

Above the table: market value, cost, unrealised result and the swing/long-term share.

![Position of a security](../images/position.png)

1. **Title** with symbol, name, ISIN, type and trading currency
2. **Kursverlauf** (price history, daily candles in trading currency) with markers for buys and sells
3. **Position**: quantity, price, price in EUR, market value, cost, result, weight, daily change, strategy, first transaction
4. **Transaktionen** of this security in the selected depot
5. **Stammdaten**: opens the [master data](masterdata.md) of the security

## Step by step

### Checking positions

1. Choose a depot, open **Portfolio**.
2. Click a column header to sort (for example by G/V % = gain/loss %).
3. Check the **Bewertung** column: anything other than "OK" means a price or exchange rate is missing; then the depot total is missing too.

### Changing the strategy of a security

1. Choose a **single depot** (in Gesamt the strategy cannot be changed because it applies per depot).
2. Pick the new value in the **Strategie** column and confirm the prompt.
3. The assignment applies from today and only to this depot; earlier periods keep the old assignment (important for the [review](review.md)).

A held swing position needs an open **swing campaign**: it is the reference quantity for profit targets, top-ups and the stop loss. When you switch to Swing, VIPER-AI starts the campaign as of today (baseline = holding before today at its cost; later buys and sells are reconciled). When you switch from Swing to Long-Term, the open campaign is closed as of the previous day; no sale is booked. If the campaign cannot be started or closed unambiguously, VIPER-AI changes nothing. No order is ever created.

### Opening a position

1. Click the row.
2. Zoom the price chart with the mouse wheel; the markers show buys (below) and sells (above).
3. Correct a transaction on the [Transactions](transactions.md) page (click the row).

## Metrics, calculation and data sources

| Column | Meaning |
|---|---|
| Stück (quantity) | current holding in the depot (Gesamt: sum of depots) |
| Kurs (price) | last closing price in trading currency |
| Marktwert | quantity × price × ECB rate (EUR) |
| Einstand (cost) | cost basis by average cost: purchase amounts + fees; a sale reduces it by quantity × average price |
| G/V, G/V % | market value − cost, relative to cost |
| Anteil | market value / invested value of the depot (excluding cash) |
| Heute (today) | close / previous close − 1 in trading currency (no currency effect) |

Swing/long-term share: sum of market values per strategy divided by the invested value.

## Reading the results

- **Weights exclude cash:** all weights refer to the invested value, so a purchase changes numerator and denominator, cash does not.
- **Weight in the position view:** refers to the selected depot. In Gesamt the same position has a smaller weight than in a single depot.
- **"Mixed"** in Gesamt: the security is Long-Term in one depot and Swing in another. The split per depot is shown in the tooltip.
- **Price in USD, values in EUR:** the price chart shows the trading currency, market value and cost are in euros.

## Example

Silverline Software (SLSW) in depot Wachstum: 23 shares at USD 116.95, price in EUR €98.74, market value €2,271, cost €3,068, unrealised −€797 (−26.0%). The transaction list shows two buys (25 and 10 shares) and a partial sale of 12 shares. The average price of the remaining 23 shares is €3,068 / 23 = €133.39.

## How it works with other functions

- New or corrected bookings: [Transactions](transactions.md).
- Goals and limits of the depot: [Depot strategy](depot-strategy.md).
- Actions per position: [Planner](planner.md).
- Analysis of a security: [Intelligence](intelligence.md).
- Master data, symbols and sector: [Master data](masterdata.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Valuation "nicht bewertet" | No current price or ECB rate | Check the Yahoo symbol in [Master data](masterdata.md), run the market data task |
| No strategy selection | Gesamt selected | Choose a single depot |
| Wrong quantity | Missing or duplicate transaction | Check and correct in [Transactions](transactions.md) |
| Cost differs from broker | Broker uses FIFO lots, VIPER-AI average cost | Expected; total cost is the same, the allocation to sales differs |
| Empty price chart | No price history | "Kurshistorie neu abrufen (prüfen)" in [Master data](masterdata.md) |
