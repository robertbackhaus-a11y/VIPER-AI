# Watchlist

## Purpose and background

The **watchlist** collects securities you are watching or considering for an entry, and held securities you follow closely. For each entry it shows price, valuation and risk: close price, distance to the 52-week high, your target entry price, a risk from 1 to 100, P/E, FCF yield and debt, plus the classification for a swing entry, the status in the entry plan and the news. Here you also set strategy, priority, target entry and sector and add new securities to the database. The engine's momentum score is no longer in the table; it remains the basis of the classification and the planner.

The watchlist is global: it applies to all depots. Strategies, however, are per depot; a strategy set in Gesamt applies to the default depot.

## The screen

![Watchlist](../images/watchlist.png)

At the top: number of entries, how many are held, timestamp; search by symbol, name or ISIN; filters by status, strategy and data quality; below them **Zur Watchlist hinzufügen** (add to watchlist) and **Neues Wertpapier aufnehmen** (onboard a new security). The table (in the picture) scrolls within itself, on narrow screens also sideways.

1. **Name**, the symbol small below it; "im Bestand" (held) when held; ⚠ when the data quality is not OK (reason in the tooltip); ISIN in the tooltip
2. **Kurs** (price) with the trading currency (price date in the tooltip) and **Zum Hoch** (to the high)
3. **Wunschkurs** (target entry), editable, below it the distance or "erreicht" (reached)
4. **Risiko** (risk) 1 to 100 (one-year volatility in the tooltip); default sort ascending
5. **KGV** (P/E), to its right **FCF-Rendite** (FCF yield) and **Verschuldung** (debt); further right strategy, sector, priority, classification, entry, news and the buttons

## Step by step

### Adding a security

1. Under **Zur Watchlist hinzufügen** enter symbol, ISIN, WKN or ID, optionally a priority.
2. **Prüfen** (check): resolves the security, writes nothing.
3. **Hinzufügen** (add).

### Onboarding a new security

1. Under **Neues Wertpapier aufnehmen** enter type (Aktie = share, or ETF), symbol and name (required) and where possible ISIN, WKN, exchange, currency, country, Yahoo and FMP symbol; optionally "nach Anlage zur Watchlist" (add to watchlist afterwards) with a priority.
2. **Prüfen**: VIPER-AI checks the input; it researches and completes nothing.
3. **Anlegen** (create) is only possible after a clean check of the unchanged form.
4. Prices are loaded by the next market data task; immediately via [Master data](masterdata.md).

### Setting strategy, priority, target entry and sector

1. Choose strategy, priority (whole number, higher = more important on a tie), target entry and sector in the table.
2. The target entry is a number greater than 0 in the security's trading currency (comma or point); an empty field clears it.
3. **Übernehmen** (apply) saves in the order strategy, priority, target entry, sector; an error stops the sequence.
4. Neither a strategy nor a target entry creates an order or a campaign; the target entry changes no planner decision.

### Removing

**Entfernen** (remove) after confirmation. Entry reason, thesis or notes of the entry are removed with it; the security itself and its transactions remain.

## Metrics, calculation and data sources

| Column | Meaning |
|---|---|
| Kurs (price) | latest close (unadjusted) in the trading currency; price date in the tooltip |
| Zum Hoch (to the high) | distance of the price to the highest close of the last 52 weeks in percent, from adjusted prices (0 = at the high); from 30 price days |
| Wunschkurs (target entry) | your entry wish; distance = (price / target − 1) × 100; "erreicht" (reached) when price ≤ target. Sorting uses the distance |
| Risiko (risk) | rank of the one-year volatility (252 trading days, needs 253 prices) among all stocks of the watchlist: max(1, round(100 × place / count)), 1 = calmest. Always the whole watchlist, independent of depot and filter. ETFs do not count ("—"); with fewer than 20 rated stocks only the volatility in the tooltip |
| KGV (P/E) | price/earnings (TTM) from the latest calculated valuation, date in the tooltip; "Verlust" (loss) when net income is not positive |
| FCF-Rendite (FCF yield) | free cash flow (TTM) relative to the market cap in percent, from the same valuation |
| Verschuldung (debt) | (financial debt − cash) / free cash flow (TTM) in years; "netto keine" (no net debt) when net debt ≤ 0; "kein Überschuss" (no surplus) when free cash flow ≤ 0; "—" for banks and insurers when the industry in the Security Master names them |
| Einstufung | result of the swing release: PROMOTE (released), KEEP_WATCHING, REJECT, DATA_INSUFFICIENT |
| Einstieg (entry) | status in the [planner](planner.md)'s entry plan, for example ENTRY_READY or WAIT_FOR_TRIGGER |
| News | symbol of the news situation of the market intelligence report (‼ high attention, ! attention, ✓ clear, ? not available); text in the tooltip |
| Sektor | sector group; "(lokal)" = from the local mapping |

A missing value is "—" with the reason in the tooltip; nothing is estimated or replaced. Empty values always sort last.

Sources: prices (Yahoo), calculated valuations (Fundamentals + Valuation task), engine assessment, market intelligence report (Market Intelligence task), sector map.

## Reading the results

- **"erreicht" (reached) is not a buy signal.** Only when the classification is PROMOTE and the planner reports ENTRY_READY does VIPER-AI plan an entry, and even then only as a simulation.
- **Risk is relative.** 80 means: calmer than only 20 % of the stocks on your watchlist. When the watchlist changes, the values change.
- **A low P/E alone is no bargain.** It rests on past earnings; VIPER-AI shows no expected earnings.
- **"News-Bericht fehlt"** (news report missing): the market intelligence report is missing or older than 24 hours.

## Example

Voltchip Semiconductor (VCHP) is held, price 64.56 USD, target entry 55: distance +17.4 %. Risk 12 means only a few stocks on the watchlist swing less. Hafenstadt Logistik (HSL) trades at 81.87 EUR below its target of 85.96 and is "erreicht" (reached); nothing is planned because of it. Kupferberg Minen (KBM) shows "Verlust" (loss) for the P/E and needs 37 years of free cash flow for its net debt.

## How it works with other functions

- Entry planning: [Planner](planner.md).
- Master data, symbols, price history: [Master data](masterdata.md).
- Sector assignment and concentration: [Sectors](sectors.md).
- In-depth analysis: [Intelligence](intelligence.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Check does not find the security | not in the database | **Neues Wertpapier aufnehmen** |
| "Anlegen" stays disabled | check not clean or form changed | fix the error, check again |
| ⚠ next to the name, data "insufficient" | fewer than 30 price days | fetch history ([Master data](masterdata.md)) |
| Risk "—" | ETF, fewer than 253 prices or fewer than 20 rated stocks | reason in the tooltip; more history or more stocks on the watchlist |
| P/E, FCF yield, debt "—" | no calculated valuation or a value is missing | complete the fundamentals ([Master data](masterdata.md)), run the Fundamentals + Valuation task ([Tasks](tasks.md)) |
| Target entry is not saved | not a number greater than 0 | enter a number with comma or point, empty to clear |
| Sector missing | symbol not in the sector map | choose a sector in the table (local mapping) |
| Strategy change has no effect in the depot | set in Gesamt (applies to the default depot) | set it in the intended depot |
