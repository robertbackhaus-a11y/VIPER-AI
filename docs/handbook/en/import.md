# Import

## Purpose and background

**Import** brings transactions from an export file into a depot: from the portfolio tracker Parqet or from a CSV file in the canonical VIPER format (for any broker whose export you reshape). It is the fastest way to load a complete history and keep it up to date. For single executions and corrections there is manual entry in [Transactions](transactions.md); both use the same processing.

Import works in two stages: **Prüfen** (check) writes nothing and shows exactly what an import would change. **Importieren** (import) writes exactly this checked state, and only if the database has not changed since the check.

## The screen

![Import](../images/import.png)

1. **Header**: supported formats, note "Prüfen schreibt nichts" (check writes nothing)
2. **Prüfen**, then **Importieren**

In the row above you choose **Datei** (file), **Depot** (target depot), **Format** (Parqet export, canonical CSV or universal CSV with field mapping) and the options **neue Wertpapiere anlegen** (create new securities) and **historische Zeilen einbeziehen** (include historical rows).

## Step by step

1. Create the export file at the broker or in Parqet.
2. **Datei auswählen** (choose file), choose **Depot** and **Format**.
3. Set the options:
   - **neue Wertpapiere anlegen** if the file contains securities VIPER-AI does not know yet;
   - **historische Zeilen einbeziehen** if older transactions (before the latest stored one) should be loaded.
4. **Prüfen.** The report shows new securities, new and existing transactions, duplicates, conflicts, skipped historical rows, expected position changes and open items.
5. **Decide the open items**, for example the strategy (Long-Term or Swing) of new positions or removing a transaction deleted in the source. Every decision requires a new check.
6. **Importieren** and confirm. The database is backed up first.

### Any CSV with field mapping

For a broker export that is neither Parqet nor the canonical format. VIPER-AI converts the file; checking and importing are the usual steps afterwards.

![Field mapping of a bank export](../images/import-universal.png)

1. **Datei auswählen**, choose the **Depot** explicitly and the format **Universelles CSV (Feldzuordnung)**.
2. **Datei analysieren** (analyse file). It shows the detected encoding, delimiter, date format and the first rows. Everything can be changed.
3. Check the **Spaltenzuordnung** (column mapping): which column holds date, type, ISIN (or WKN, symbol, name), shares, price, amount, fees, taxes, exchange rate, net amount, currency, broker, reference, target depot and note. Without a currency column, enter one currency for all rows.
4. Check the **Zahlenformat** (number format) of each column. If it is ambiguous, for example a column with only values like `1.085`, choose decimal point or decimal comma. VIPER-AI does not guess.
5. Map the **Transaktionsarten** (transaction types): known labels such as "Kauf" or "Dividend" are preset, unknown ones must be mapped or set to "nicht importieren". Deposits, withdrawals, splits, bonus shares, interest and reversals are never imported: cash and splits belong on the [Capital](capital.md) page, a reversal in [Transactions](transactions.md).
6. Optionally **Als Profil speichern** (save as profile); for the next export of the same broker **Profil laden** (load profile).
7. **Zuordnung anwenden** (apply mapping). The list names every row that is not imported, with the reason. A faulty row is left out and does not hold up the others.
8. Continue with **Prüfen** and **Importieren** as above.

The exchange rate is read as "1 EUR = rate × trading currency" (switchable). With a rate, price and amount are converted to EUR; fees, taxes and net amount are then EUR amounts, as in the transaction form. A net amount checks the gross amount or provides it when the amount is missing. Rows with another target depot are left out; import the same file with that depot for them. Running the same import twice books nothing twice, and a transaction missing from a later file is not deleted. A row the depot already holds (same security, kind, day, shares and amount, also when entered by hand or in the table) is left out as "bereits gebucht" (already booked).

**VIPER-CSV-Vorlage herunterladen** (top right) provides a file in the canonical format with fictitious example rows to fill in.

## Metrics, calculation and data sources

| Classification | Meaning |
|---|---|
| new | will be inserted |
| DUPLICATE | the same transaction (security, type, time, quantity, price, amount, fees, taxes, currency, broker) already exists; skipped |
| CONFLICT | same transaction with a differing value; never written, only reported |
| NEW_HISTORICAL | older than the latest stored transaction; only with "include historical rows" |
| SOURCE_TRANSACTION_REMOVED | a previously imported transaction is missing from a Parqet export; removed only on explicit request |

After the import the positions of the affected securities are rebuilt from all transactions (average cost, splits considered), strategies assigned and open swing campaigns reconciled with new buys and sells. The backup is stored as `<database>.<format>-import-<timestamp>.bak` next to the database.

Formats: canonical CSV (UTF-8, comma or semicolon, decimal point, ISO date) and Parqet export (semicolon, decimal comma). The field reference is in the repository's import documentation (`docs/trading-import.en.md`).

## Reading the results

- **The same file imported twice** inserts nothing: all rows are then duplicates.
- **Conflicts** are almost always corrections in the source. Check the difference and correct the stored transaction in [Transactions](transactions.md) if needed.
- **"Die Datenbank hat sich seit der Prüfung geändert"** (the database changed since the check): nothing was written; check again.

## Example

You export depot Vorsorge from Parqet (all transactions since 2023). The first check into the empty database reports 20 new transactions, 5 new positions and the open item "Strategie fehlt" (strategy missing) for five securities. You choose Long-Term for all, check again and import. A month later you import the new export: 18 duplicates, 2 new transactions (one buy, one dividend).

## How it works with other functions

- Stored transactions, correction, cancellation: [Transactions](transactions.md) (imported bookings carry the origin "Import").
- Holdings and results: [Portfolio](portfolio.md), [Dashboard](dashboard.md), [Review](review.md).
- New securities need prices: [Master data](masterdata.md), [Tasks](tasks.md).

## Limitations, common errors and fixes

| Message | Fix |
|---|---|
| Security unknown | tick "neue Wertpapiere anlegen" or onboard the security first ([Watchlist](watchlist.md)) |
| Historical rows skipped | tick "historische Zeilen einbeziehen" and check again |
| Swing campaign cannot be initialised | create the campaign with `viper-ai run Manage-TradingSwingCampaigns.py` |
| File not readable | check the format (Parqet/canonical) and separator |

The import file is only copied into the settings folder so the check can read it. Import never places an order.
