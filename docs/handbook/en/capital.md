# Capital

## Purpose

The page **Kapital** maintains two things that are not a buy or a sale, and compares the depot with the broker:

1. the **cash** of a depot: a new balance from the broker, a deposit or a withdrawal,
2. the **stock split** of a security,
3. the **reconciliation with the broker**: shares, cost basis and cash of the statement against VIPER-AI.

Both use the existing logic (capital state per depot and corporate actions). No booking is invented.

![Page Capital with reconciliation](../images/capital.png)

## Cash

Cash is a **balance at a date**, not a booking. The top shows the current balance of the selected depot (in the total view the sum of all depots).

1. Select exactly one **Depot** at the top. Nothing can be saved in the total view.
2. Choose the **Art** (kind):
   - **Einzahlung** (deposit) or **Auszahlung** (withdrawal): the **Betrag** (amount) raises or lowers the latest balance of the depot.
   - **Neuer Cash-Stand (laut Broker)** (new balance): the amount replaces the balance, optionally with a **Kauflimit** (buying power).
3. Enter the **Stichtag** (date) and an optional **Notiz** (note).
4. **Prüfen** (check) shows the cash before and after and writes nothing. **Speichern** (save) is only possible for exactly the checked values.

Refused: a withdrawal above the existing cash, a deposit or withdrawal without an earlier balance (set the balance first), and a date before the latest recorded balance.

> **Not the same as transactions:** buys, sales and dividends adjust the cash on the page [Transactions](transactions.md) ("Cash anpassen"). Entering the same amount here again counts it twice.

## Stock split

A split changes the number of shares, not the cost basis.

1. Choose the **Wertpapier** (security). Earlier corporate actions and the position in every depot appear below.
2. Enter **Wirksam ab** (effective from), **Stück neu** (new shares) and **Stück alt** (old shares). Example: 4 : 1 turns 1 share into 4; a reverse split 1 : 10 turns 10 shares into one.
3. **Prüfen** shows the positions of all depots before and after, without saving.
4. **Speichern** records the split and rebuilds every position of the security in one step. If the rebuild fails, the split is not saved either.

An identical split is not accepted a second time.

## Reconciliation with the broker

The reconciliation shows whether VIPER-AI knows the same depot as the broker. It writes nothing and corrects nothing.

1. Choose exactly one **depot** at the top. The table lists its positions with shares and cost basis in VIPER-AI.
2. For each position enter **Broker: Stück** (shares) and **Broker: Einstand** (cost basis) from the statement. An empty field counts as "not given". Add a security held only at the broker with **Position hinzufügen** and its ISIN, symbol or WKN. Rows of the broker overview can also be pasted into the field below (ISIN; shares; cost basis, separated by tab or semicolon).
3. Optionally enter **Cash laut Broker**.
4. **Abgleichen** shows the difference and the state of each position: "stimmt" (matches), "Abweichung" (shares or cost basis differ), "nur beim Broker" (broker only), "nur in VIPER-AI" or "unbekannt" (not in the master data). Rounding up to 0.02 counts as equal.

Below, **possible double entries** are listed: bookings with the same security, kind, day, shares and amount, for example entered once by hand and once from a file. Two real partial fills look the same, so this is only a hint.

**Fixing a difference:** record the missing booking on the page [Transactions](transactions.md), correct or cancel a wrong one, or set the cash above as a new balance. VIPER-AI never creates a balancing booking.

> **Example:** VIPER-AI shows 10 shares at a cost basis of €1,001, the broker 9 shares at €1,001.50. Result: deviation in shares and cost basis, −1 share and +€0.50. Usually a partial sale is missing.
