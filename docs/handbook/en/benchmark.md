# Benchmarking

How did your investments compare with an alternative chosen in advance? Select a depot or Total in the header and open [Depot strategy](depot-strategy.md). Each view has its own history. Total includes the active depots and has an independent benchmark.

## Manage benchmarks

Open Benchmarking and then "Manage benchmarks" (the same management is also on Depot strategy). A benchmark
consists of one or more securities whose weights add up to exactly 100%: a single index, a single ETF or a
weighted combination. Index and ETF stay distinct types: the quote type decides how the series is read, not
the name.

1. Under "New benchmark" enter a name and choose security, quote type and weight per row. "+ Referenz" adds
   a row; "Remove" removes exactly the row its button is in.
2. "Create benchmark" saves. Invalid input is refused with a specific message, for example a missing or
   duplicate security, a weight outside 0–100% or a total other than 100%.
3. "Edit" loads a benchmark into the form; "Save changes" stores new components and weights. "Rename" jumps
   straight to the name field.
4. "Delete" removes only the definition. If it was the default benchmark of a view, that view has none
   afterwards. Stored depot assignments and their history remain.

Under "Assignment of this view" individual historical assignments can be deleted selectively, for example a
faulty blend from a specific effective date. The comparison then uses the remaining entries.

### Default benchmark per view

The default benchmark applies per view, that is per depot or for Total, and is preselected and calculated
on the Benchmarking page. A depot does not inherit the default of Total. "No default benchmark" removes it.
It never overwrites an individual assignment: a stored history stays unchanged.

MSCI World is supplied. No verified index series is available (IE00B4L5Y983 is the iShares Core MSCI World
ETF, not the index), so the SPDR MSCI World UCITS ETF (IE00BFY0GT14) with adjusted price history is offered
as "MSCI World (ETF, bereinigt)" and labelled "substitute reference" once its prices exist. The migration
`Migrate-TradingBenchmarkDefinitions.py --write` can run any number of times: the standard reference is
recognised by its content, also after a rename, and never created twice. No artificial prices, portfolio
positions or transactions are created.

## Set up the reference

1. Check the symbol, currency and provider identifier in the security master. To add a missing security, use the onboarding form on the Watchlist page. Select Index or ETF and enter the exact Yahoo symbol, including a leading ^ where applicable. Watchlist membership is optional.
2. In Depot strategy, choose an effective date with closing prices. Backdate an assignment only when you can establish what the mandate was at that time.
3. Choose the reference and quote type. A price index uses the published close excluding distributions. A total return index already includes reinvestment in its published level. Check the provider for gross or net treatment. Adjusted ETF uses adjusted_close only. The provider determines dividend and split adjustments. Selecting a type labels the series. It cannot supply missing dividends.
4. Use 100% for one reference. For a blend, add rows with + Reference and distribute exactly 100% across distinct securities.
5. Save and check the new entry. To change the target, save the complete new basket with a different effective date. One assignment per date is allowed. The old basket earns the return through that close. The next interval starts with the new basket at the same close.
6. Run the existing market data and FX updates. The history importer includes saved references. For missing data check the symbol, source, field and date. Saving creates no investment, trade or order.

![Figure 1 – Depot strategy, Total. Fictional AAA and BBB weighted 60% total return and 40% adjusted ETF.](../images/benchmark-strategy-en.png)

## Read a comparison

Open Benchmarking. Select an available benchmark directly at the top. Switching does not change the depot 
strategy: it only changes the comparison series for this request. The whole selected period is calculated 
against the selected benchmark. The historically assigned depot benchmark remains available as its own 
choice. A temporary comparison selection does not change any stored benchmark history; the selection 
applies to the current view only.

Open Benchmarking. Choose 1M, 3M, 6M, 1Y, 3Y, 5Y, MAX or enter two trading dates for a custom period. Presets end on the latest stored trading day of portfolio securities. If the start or end falls on a day on which not every reference is quoted, the last common close within seven days applies. An assignment dated on a weekend takes effect at the first following close; a switch dated on a non-trading day takes effect at the last close common to both baskets before it. MAX begins at the later of first valuation and first assignment. Check the actual dates above the figures. The current benchmark appears at the top. The chart lists the assignments that applied during your window.

![Figure 2 – One year of fictional data. The solid portfolio and dashed benchmark both start at 100.](../images/benchmark-benchmark-en.png)

The demo earned 41.27% compared with 33.91%. The difference is 7.36 percentage points. The portfolio ended 5.50% above the benchmark in relative terms. The chart shows when the lead emerged. Dashboard, Review, Monitoring, Intelligence and Chat link to this comparison. The short line there shows the whole covered period (MAX) with its dates.

## EUR calculations

- Time-weighted return. Each daily factor is (closing value − net inflows + net dividends) divided by the previous portfolio value. Purchases, sales and transfers are external flows of the securities portfolio. Fees and taxes follow the portfolio engine. Dividends count as income. Multiply the factors starting at 100. A purchase of €200 that raises a €1,000 holding to €1,200 earns 0%.
- Benchmark. Each common interval uses closing levels converted at historical EUR rates. Sum each ratio of consecutive EUR prices times its target weight to get the interval factor. Reset weights at every common close. A 60/40 basket with +10% and −5% earns +4%. A switch links the two series without a jump. Rebalancing costs are excluded.
- Cumulative percentage return equals ending level minus 100. The spread is portfolio minus benchmark in percentage points. Relative return equals 100 × (portfolio ending level / benchmark ending level − 1). For at least 365 calendar days, geometric annual return is (ending level / 100) raised to (365 / days) minus 1.
- Portfolio valuation uses the existing price-age and historical FX rules. Each component needs unique positive quotes from a consistent source and currency within each segment. Missing quotes are neither interpolated nor carried forward: for single days without a reference price (different holidays) portfolio and benchmark are compared up to the next common close, and the page states how many such days there are. Gaps longer than seven calendar days prevent the comparison. Check the reason and select a covered period. A price index excludes distributions and may therefore lag a portfolio receiving income.

## Risk and recovery

Both indices use the same return intervals. Standard deviations use the population convention. Annualizing with √252 assumes ordinary trading intervals. Short samples and differences in trading calendars limit interpretation.

| Measure | Calculation and interpretation |
|---|---|
| Volatility | Standard deviation of interval returns × √252. |
| Maximum drawdown | Largest percentage decline from an earlier peak within the window. |
| Recovery | Calendar days from the trough until the former peak is reached. A dash means no observed recovery or no decline. |
| Beta | Covariance of paired returns divided by benchmark variance. A value of 1 means equal linear sensitivity. |
| Tracking error | Standard deviation of interval return differences × √252. |
| Information ratio | Mean difference × 252 divided by tracking error in matching units. |
| Sortino | Mean return × √252 divided by the root mean square of negative returns. Positive intervals enter the denominator as zero. Target 0%. |
| Sharpe | Excess return above a matching risk-free EUR series per unit of volatility. That series is unavailable. |

Beta, tracking error, information ratio and Sortino require at least 20 intervals. Ratios with zero denominators are unavailable. A dash indicates missing or insufficient information.

## Attribution and limitations

Group results by security, sector, strategy or quote currency. Investment Review adds absolute EUR results between closing valuations including net dividends. Positions are grouped by symbol. Strategy reflects the initial assignment and sector uses the available mapping. Quote currency groups results and does not isolate the effect of exchange rates. Unknown amounts prevent a complete group total.

EUR profit depends on capital invested. It cannot be directly converted into time-weighted percentage points. Available cash snapshots cannot establish historical cash returns. Without historical benchmark constituents, weights and returns, only the overall spread can be attributed reliably to the comparison. Chat and Intelligence interpret calculated figures. No orders are placed.

[Back to the user guide](README.md)
