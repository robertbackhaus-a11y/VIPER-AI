# Transactions

## Purpose and background

Transactions are the basis of all holdings, costs, realised results, dividends and returns. The **Transaktionen** page shows all stored bookings and lets you **record** buys, sells, dividends and depot transfers **manually**, and **correct** or **cancel** existing bookings.

Record only transactions **that were actually executed at the broker**. VIPER-AI is not connected to any broker and places no orders. Manual entry complements the [import](import.md): it suits single executions, brokers without an export file, and corrections.

Every manual booking runs through the same processing as an import: resolve the security, detect duplicates, rebuild holding and cost with the average-cost method, reconcile strategy and swing campaign. There is no second calculation logic.

## The screen

![Transaction list](../images/transactions.png)

1. **Search** for symbol or name
2. **Filter** by type (Kauf = buy, Verkauf = sell, Dividende = dividend, Kosten = cost, Einlieferung = transfer in, Auslieferung = transfer out)
3. **Transaktion erfassen** (record transaction): opens the entry form
4. **Art** (type) of the booking
5. **Herkunft** (origin): "manuell" (recorded in VIPER-AI) or "Import" (from an export file)
6. **Depot** of the booking

Clicking a row opens that booking for **correction**.

![Entry form with a partial sale in US dollars](../images/transaction-form.png)

1. **Art**: Kauf, Verkauf, Dividende or Depotübertrag (transfer)
2. **Wertpapier** (security): held and known securities; "Neues Wertpapier (ISIN eingeben)" creates a new one
3. **Devisenkurs** (exchange rate, 1 EUR = … trading currency); empty = booking in the trading currency
4. **Taxes** separately: KapESt (German capital gains tax), Soli (solidarity surcharge), KiSt (church tax), Quellensteuer (withholding tax)
5. **Nettobetrag (tatsächlich)** (actual net amount) per the contract note; empty = calculated
6. **Auswirkung prüfen** (check effect): computes the booking without saving

![Effect before saving](../images/transaction-effect.png)

1. **Auswirkung prüfen** has run
2. **Auswirkung (noch nicht gespeichert)** (effect, not yet saved): booking, conversion, gross, fees, taxes, net, position before and after, realised result, cash
3. **Speichern** (save) is possible only now, and only for exactly the checked values

## Step by step

### Recording a buy or sell

1. Choose the depot at the top (it is preset in the form) and click **Transaktion erfassen**.
2. Choose **Art**, check **Depot**, choose **Wertpapier**.
3. Enter the **Handelstag** (trade date, not in the future). A **Uhrzeit** (time) is only needed if several bookings of the same type for the same security occur on one day.
4. Enter **Stückzahl** (quantity) and **Kurs** (price) in trading currency. **Handelswährung** (trading currency) is preset from the security.
5. Leave **Bruttobetrag** (gross amount) empty (= quantity × price) or enter it from the contract note; it must match quantity × price.
6. For foreign currency enter the **Devisenkurs** of the contract note (1 EUR = x USD). The booking is then kept in euros.
7. Enter **Gebühren** (fees) and taxes (KapESt, Soli, KiSt, Quellensteuer) from the contract note.
8. Enter the **Nettobetrag (tatsächlich)** from the contract note. VIPER-AI checks it against gross ± fees ± taxes (tolerance 0.02).
9. Optional: **Broker**, **Referenz** (reference, for example the contract note number) and **Notiz** (note).
10. Optional: **Cash des Depots entsprechend anpassen** (adjust the depot's cash): the new cash balance is stored as a new balance.
11. **Auswirkung prüfen**, read the result, then **Speichern**.

If you change a field after the check, "Die Angaben haben sich geändert: bitte erneut prüfen" (values changed, please check again) appears. Saving is possible again only after a new check.

### New security on purchase

Choose "Neues Wertpapier (ISIN eingeben)" and enter ISIN and name. The check reports that a new security will be created. If the new position has no strategy yet, choose Long-Term or Swing under **Strategie einer neuen Position**. Prices are available after the next market data run or after fetching them in [Master data](masterdata.md).

### Recording a dividend

Art **Dividende**, security, payment date, **gross amount** of the dividend, withheld taxes (for foreign securities usually withholding tax plus KapESt and Soli on the remainder) and the credited **net amount**. Quantity and price stay empty.

### Depot transfer

Art **Depotübertrag**, source depot (**Depot**), **Zieldepot** (target depot), security and quantity. VIPER-AI books a transfer out in the source depot and a transfer in in the target depot and carries the proportional cost across. No realised result and no cash movement arise. The check shows both depots before and after.

### Correcting

1. Click the row in the list; the form opens with the stored values.
2. Change fields, **Auswirkung prüfen**, **Speichern**.
3. Holding, cost, the realised results of all later sales and the depot history are recalculated. The previous values remain recorded in the booking.

Depot, security and type of a booking cannot be changed; cancel and re-enter instead. If the booking is linked to a swing campaign, quantity and date stay fixed so the campaign remains consistent; price, fees, taxes and notes can be changed.

### Cancelling

Manually recorded bookings have the button **Stornieren** (cancel) in the correction form. After confirmation the booking is deleted (a transfer together with its counterpart) and everything after it is recalculated. Optionally the cash balance is reset too. Imported bookings are not cancelled but corrected or fixed in the source, because the next import would bring them back. A booking that opened a swing campaign can be cancelled only after editing the campaign.

### Several transactions at once

![Several transactions with a check per row](../images/transactions-batch.png)

1. **Mehrere erfassen** (enter several) opens a table. Choose the **Depot** (required), optionally broker and currency for all rows.
2. Enter rows or copy them from a spreadsheet and paste them into the field below the table (columns as in the table; a header row with the column names is allowed). Type: Kauf, Verkauf, Dividende or Anfangsbestand. Numbers with decimal comma or point.
3. **Alle prüfen** (check all). Every row is booked on a copy; the column **Prüfung** shows "ok" or the error, below are the positions before and after.
4. Fix errors and check again, then **Alle buchen** (book all): all rows or none are booked. If a row fails only while booking, only the bookings are taken back; prices and news a scheduled task loaded meanwhile stay.

A row that is already booked (same security, type, day, shares and amount) is refused, so a table sent twice books nothing twice. Enter an equally sized second partial fill on its own with its time; depot transfers also on their own.

### Taking over an opening holding

For an existing depot without its complete purchase history: the holding is taken over at a **Übernahmestichtag** (takeover day) without inventing earlier purchases.

1. **Transaktion erfassen** and choose the kind **Anfangsbestand (Übernahme)**; choose depot and security.
2. Enter the **Übernahmestichtag**, the **Stückzahl** (shares) and the **Einstandswert** (cost basis) or **Ø Kaufkurs** (average price) from the statement. A missing one is derived from the other.
3. Optionally the **Ursprüngliches Kaufdatum** (original purchase date) and the **Cash des Depots zum Stichtag** (cash at the takeover day, once per depot).
4. Choose the **Strategie** (required). For Swing also **Swing-Kampagne ab** (campaign start), at the earliest the takeover day.
5. **Auswirkung prüfen**, then **Speichern**.

The takeover is listed as "Anfangsbestand". Returns and the [Investment review](review.md) count from the takeover day: the holding enters at its market value of that day, the gain made before is no return; the cost basis stays the one entered. Without a price on the takeover day the return across that day stays unknown. If the depot already has bookings of the security up to the takeover day, the takeover is refused so nothing counts twice. To change it, cancel and enter it again.

## Metrics, calculation and data sources

| Item | Rule |
|---|---|
| Gross (EUR) | quantity × price in trading currency ÷ exchange rate |
| Buy: debit | gross + fees + taxes |
| Sell: credit | gross − fees − taxes |
| Dividend: credit | gross − taxes − fees |
| Cost after a buy | previous cost + gross + fees + taxes (for example financial transaction tax) |
| Average price | cost ÷ quantity |
| Realised result of a sale | gross − fees − quantity × average price (before tax) |
| Cost after a sale | previous cost − quantity × average price |
| Total taxes | KapESt + Soli + KiSt + withholding tax |
| Cash after the booking | last cash balance of the depot ± net (only with "adjust cash") |

Taxes are stored as shown on the contract note; VIPER-AI does not recompute them. The [planner](planner.md)'s tax estimate (26.375% on gains) is independent of this.

## Reading the results

- **Position vorher → nachher** (before → after) shows quantity, cost, average price and realised result of the depot.
- **The average price stays the same on a sale.** A sale reduces quantity and cost in the same proportion.
- **Realised result before tax:** taxes reduce the credit but not the realised result.
- **Warning "… würden … Stück abgehen, im Depot lagen aber nur …"** (… shares would leave, but only … were held): the sale (also a backdated entry or correction) would make the holding negative on some day. Nothing is saved.
- **Cash "nur wenn ‚Cash anpassen' gewählt ist"**: without the tick the cash balance stays unchanged.

## Example

Partial sale of Voltchip Semiconductor (VCHP) in depot Wachstum on 22 December 2026: 20 shares at USD 112.50, exchange rate 1.1750, fees €4.90, KapESt €106.41, Soli €5.85, net per contract note €1,797.73.

| Step | Value |
|---|---|
| Gross | 20 × USD 112.50 = USD 2,250.00 ÷ 1.1750 = €1,914.89 |
| Taxes | 106.41 + 5.85 = €112.26 |
| Net | 1,914.89 − 4.90 − 112.26 = €1,797.73 (matches the contract note) |
| Position before | 80 shares, cost €5,937.41, avg €74.22 |
| Proportional cost | 20 × 74.22 = €1,484.35 |
| Realised result | 1,914.89 − 4.90 − 1,484.35 = €425.64 |
| Position after | 60 shares, cost €4,453.06, avg €74.22 |
| Cash (with tick) | €9,200.00 → €10,997.73 |

Other typical cases:

- **Buy:** 10 shares at €50.00 plus €4.90 fees give a €504.90 debit; cost rises by €504.90, the average price of the new shares is €50.49.
- **Full sale:** quantity and cost go to 0; the whole result is realised, and the position appears as closed in the [review](review.md).
- **Dividend in USD:** USD 100.00 gross, rate 1.10 = €90.91; 15% withholding tax €13.64, KapESt €9.09, Soli €0.50; net €67.68.
- **Depot transfer:** 10 ABP shares from Wachstum to Vorsorge; cost of €1,142.26 moves along, no result.
- **Correction:** a buy was recorded with €4.90 instead of €9.90 fees. After the correction the cost rises by €5.00 and the realised result of a later partial sale falls proportionally.

## How it works with other functions

- Holdings and costs: [Portfolio](portfolio.md), [Dashboard](dashboard.md).
- Cash and reserve: [Depot strategy](depot-strategy.md), [Planner](planner.md).
- Swing campaigns: a buy or sell of a swing position is automatically recorded as a top-up or reduction of the open campaign. A full sale does not close the campaign automatically (as with import); close it with `viper-ai run Manage-TradingSwingCampaigns.py` before you later buy the same security again as a new swing position.
- Returns and contributions: [Review](review.md).
- Origin "Import": [Import](import.md).

## Limitations, common errors and fixes

| Message | Meaning | Fix |
|---|---|---|
| Der Handelstag liegt in der Zukunft | only executed transactions | enter the execution date |
| Bruttobetrag passt nicht zu Stückzahl × Kurs | typo or price in the wrong currency | check the price in trading currency, leave gross empty |
| Nettobetrag passt nicht zu Brutto ± Gebühren ± Steuern | an amount is missing or wrong | compare all tax types with the contract note |
| Die Position wird in EUR geführt … | foreign currency without exchange rate | enter the exchange rate of the contract note |
| Ein Verkauf braucht ein Wertpapier, das im Depot liegt | wrong depot selected | check the depot or record a transfer |
| Für diesen Tag gibt es bereits zu viele gleichartige Buchungen | same day, same type | enter a time |
| Die neue Position hat noch keine Strategie | first purchase | choose a strategy in the form |
| Nur manuell erfasste Transaktionen können storniert werden | imported booking | correct it or fix it in the source |
| … hat die Swing-Kampagne eröffnet … | first booking of the campaign | edit the campaign first (`viper-ai run Manage-TradingSwingCampaigns.py`) |

Not supported: corporate actions other than stock splits, a tax calculation of its own, and FIFO lots.
