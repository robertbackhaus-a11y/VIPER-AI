# Master data

## Purpose and background

Master data describes a security: name, ISIN, WKN, exchange, trading currency, country, industry, sector group and the symbols under which data sources list it (Yahoo for prices, SEC CIK for US fundamentals, FMP). Wrong master data is the most common cause of missing prices, wrong currencies and missing fundamentals. The **Stammdaten** page shows gaps and allows controlled corrections with an audit log.

## The screen

![Master data overview](../images/masterdata.png)

1. **Securities with data gaps** (held or on the watchlist); "alle aktiven Wertpapiere" (all active securities) shows all

![Master data of one security](../images/masterdata-edit.png)

1. **Stammdaten bearbeiten** (edit master data): field, current value, suggestion with origin
2. **Vorschläge holen** (fetch suggestions): queries Yahoo, ISIN services and SEC and fills only the suggestion column
3. **Prüfen** (check), then **Speichern** (save)
4. **Kurshistorie** (price history): extent of the price series, listing, "Kurshistorie neu abrufen (prüfen)" (re-fetch price history, check)
5. **Änderungsprotokoll** (change log): every change with old and new value

## Step by step

1. Click a security in the gap list (or **Stammdaten** on the position or in the watchlist).
2. **Vorschläge holen**. Take single suggestions or **Alle Vorschläge übernehmen** (take all suggestions) into the form.
3. Check the values and change them by hand if needed. ISIN and type cannot be changed; they define the security.
4. **Prüfen**. A new Yahoo symbol is fetched and classified first: correction, symbol change, other listing or other security. Unclear cases are blocked with a reason. A new SEC CIK is checked against the SEC ticker list.
5. **Speichern** is possible only after a clean check.
6. For "Kurshistorie nicht aktuell" (price history not current) or after a listing change: **Kurshistorie neu abrufen (prüfen)**. The new series is checked first, then replaced in one step.

## Metrics, calculation and data sources

| Gap | Effect |
|---|---|
| Yahoo symbol missing | no prices, no valuation, no market value |
| Trading currency missing or wrong | wrong conversion |
| SEC CIK missing | no SEC fundamentals (US issuers only; otherwise investor-relations reports) |
| Sector missing | no check against the sector limit, note "Sektor unbekannt" |
| Price history not current | no price for more than 5 days; the value counts as stale |

The market data task fills empty symbol, exchange and currency fields automatically from the verified Yahoo listing (empty fields only). A split reported by Yahoo that exactly explains a price deviation is reloaded by the task itself.

## Reading the results

- **Vorschlag (Herkunft)** (suggestion, origin): only a suggestion; nothing is saved without check and save.
- **Conflict:** if the values changed in the meantime (for example by a task), the page shows the conflict; "Aktuelle Werte neu laden" (reload current values).
- **Partial success sector:** if the sector was not saved, the page shows "Sektor erneut speichern" (save sector again).

## Example

Prairie Foods (PRFD), Silverline Software (SLSW) and Voltchip (VCHP) report "SEC-CIK fehlt" (SEC CIK missing), the Weltmarkt Index ETF (WMIX) "Sektor fehlt" (sector missing). For SLSW "Vorschläge holen" returns a CIK from the SEC ticker list; after check and save the fundamentals task loads the quarterly reports on Sunday. For the ETF "Sektor fehlt" is expected: ETFs are assigned through their composition (look-through), see [Sectors](sectors.md).

## How it works with other functions

- Prices for [Portfolio](portfolio.md), [Dashboard](dashboard.md), [Planner](planner.md).
- Fundamentals for [Decision support](decision-support.md), [Intelligence](intelligence.md), [Monitoring](monitoring.md).
- Sectors for [Sectors](sectors.md), [Portfolio construction](construction.md) and the sector limit of the [depot strategy](depot-strategy.md).

## Limitations, common errors and fixes

| Message | Fix |
|---|---|
| "Migration fehlt" at the top of the page | checking works, nothing is saved; `viper-ai run Migrate-TradingSecurityMasterAudit.py --write` |
| Yahoo symbol "other security" blocked | the symbol belongs to another issuer; find the correct listing |
| SEC CIK "other issuer" | CIK does not match the ticker; nothing was saved |
| Price series wrong after a split | "Kurshistorie neu abrufen (prüfen)" |
