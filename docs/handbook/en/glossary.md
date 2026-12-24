# Glossary

| Term | Meaning |
|---|---|
| **ADD** | top-up of a swing position, at most 25% of the original quantity, by default once per campaign |
| **Engine action** | result of fixed rules for a position: SELL, TRIM, ADD, BUY, HOLD, WATCH. A simulation, not an order |
| **Anteil (weight)** | market value of a position divided by the depot's invested value, excluding cash |
| **Average-cost method** | cost = sum of purchase amounts including costs; a sale reduces cost by quantity × average price. Brokers usually compute tax by FIFO, so realised results can differ |
| **BUY** | purchase; for candidates only after PROMOTE and ENTRY_READY |
| **Cash reserve** | part of cash the planner never invests; per depot in the [depot strategy](depot-strategy.md) |
| **Correlation cluster** | positions whose daily returns move together at least at the correlation threshold (standard 0.70); limited jointly like a sector |
| **Corridor (target band)** | minimum and maximum share for long-term or swing |
| **Cost basis (Einstand)** | acquisition cost of the held shares including fees |
| **Depot** | a holding with its own transactions, cash and strategy, for example per person or purpose |
| **Depot strategy** | goal, horizon, principles, corridors, reserve, limits and swing rules of a depot |
| **ECB rate** | reference rate of the European Central Bank for conversion into euros; at most 5 days old |
| **Effective exposure** | weight of a company directly plus its share in held ETFs (plus other share classes of the same issuer) |
| **Entry score** | momentum score × data quality; order of entry planning |
| **External funding** | planning switch: purchases beyond cash may be planned. Books nothing |
| **Gesamt (total)** | combination of all active depots with a composed strategy |
| **HOLD** | hold |
| **KapESt, Soli, KiSt** | German capital gains tax (25%), solidarity surcharge (5.5% of it) and church tax |
| **Long-Term** | long-term investment without the engine's profit targets and stop loss |
| **Look-through** | breakdown of an ETF into its sectors and companies |
| **Momentum score** | technical score from trend, performance, RSI and drawdown; from 20 a swing entry counts as triggered |
| **Order** | buy or sell instruction at the broker. VIPER-AI places no orders |
| **PROMOTE** | watchlist security released for a swing entry; not yet a purchase |
| **Quellensteuer** | withholding tax deducted abroad, for example on US dividends |
| **Realised result** | sale proceeds minus fees minus proportional cost, before tax |
| **SELL** | full sale (stop loss, trend break, maximum holding period) |
| **SMA50 / SMA200** | moving average of the last 50 or 200 closing prices |
| **Stop loss** | loss against cost (standard 15%) at which the engine proposes selling a swing position |
| **Swing** | time-limited position (up to 6 months) with profit targets, top-up and stop loss |
| **Swing campaign** | frame of a swing position: opening, original quantity, top-ups, partial sales |
| **Thesis / counter-thesis** | arguments for and against an investment with evidence ([Intelligence](intelligence.md)) |
| **TP1 / TP2** | profit targets 1 and 2 (standard 20% and 25%): partial sale of 25% or up to 75% of the original quantity |
| **TRIM** | partial sale |
| **TWR (time-weighted return)** | return without the influence of deposits and withdrawals |
| **Unrealised result** | market value minus cost |
| **WATCH** | watch |
