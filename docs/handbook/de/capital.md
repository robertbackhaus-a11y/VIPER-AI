# Kapital

## Zweck

Die Seite **Kapital** pflegt zwei Vorgänge, die keine Kauf- oder Verkaufsbuchung sind, und vergleicht das Depot mit dem Broker:

1. den **Cash-Bestand** eines Depots: neuer Stand laut Broker, Einzahlung oder Auszahlung,
2. den **Stock-Split** eines Wertpapiers,
3. den **Abgleich mit dem Broker**: Stückzahlen, Einstandswerte und Cash laut Depotauszug gegen die Werte in VIPER-AI.

![Seite Kapital mit Abgleich](../images/capital.png)

Beides läuft über die vorhandene Fachlogik (Kapitalstand je Depot und Kapitalmaßnahmen). Es entsteht keine erfundene Buchung.

## Cash-Bestand

Der Cash ist ein **Bestand zum Stichtag**, keine Buchung. Oben steht der aktuelle Stand des gewählten Depots (in der Gesamtsicht die Summe aller Depots).

1. Oben genau ein **Depot** wählen. In der Gesamtsicht lässt sich nichts speichern.
2. **Art** wählen:
   - **Einzahlung** oder **Auszahlung**: der **Betrag** erhöht oder senkt den letzten Stand des Depots.
   - **Neuer Cash-Stand (laut Broker)**: der Betrag ersetzt den Stand, optional mit **Kauflimit**.
3. **Stichtag** und optional eine **Notiz** eintragen.
4. **Prüfen** zeigt Cash vorher und nachher und schreibt nichts. **Speichern** ist nur für genau die geprüften Werte möglich.

Abgelehnt werden eine Auszahlung über den vorhandenen Cash, eine Ein- oder Auszahlung ohne bisherigen Stand (zuerst den Stand setzen) und ein Stichtag vor dem letzten erfassten Stand.

> **Abgrenzung:** Käufe, Verkäufe und Dividenden passen den Cash auf der Seite [Transaktionen](transactions.md) an („Cash anpassen“). Wer denselben Betrag hier noch einmal einträgt, zählt ihn doppelt.

## Stock-Split

Ein Split ändert die Stückzahl, nicht den Einstandswert.

1. **Wertpapier** wählen. Darunter erscheinen bisherige Kapitalmaßnahmen und die Position in jedem Depot.
2. **Wirksam ab**, **Stück neu** und **Stück alt** eintragen. Beispiel: 4 : 1 macht aus 1 Aktie 4; ein Reverse-Split 1 : 10 macht aus 10 Aktien eine.
3. **Prüfen** zeigt die Positionen aller Depots vorher und nachher, ohne zu speichern.
4. **Speichern** erfasst den Split und baut alle Positionen des Wertpapiers in einem Schritt neu auf. Scheitert der Neuaufbau, wird auch der Split nicht gespeichert.

Ein identischer Split wird kein zweites Mal angenommen.

## Abgleich mit dem Broker

Der Abgleich zeigt, ob VIPER-AI dasselbe Depot kennt wie der Broker. Er schreibt nichts und korrigiert nichts.

1. Oben genau ein **Depot** wählen. Die Tabelle listet dessen Positionen mit Stück und Einstand laut VIPER-AI.
2. Je Position **Broker: Stück** und **Broker: Einstand** aus dem Depotauszug eintragen. Ein leeres Feld zählt als „nicht angegeben“. Ein Wertpapier, das nur beim Broker liegt, mit **Position hinzufügen** und ISIN, Symbol oder WKN ergänzen. Zeilen der Depotübersicht lassen sich auch in das Feld darunter einfügen (ISIN; Stück; Einstand, getrennt durch Tabulator oder Semikolon).
3. Optional **Cash laut Broker** eintragen.
4. **Abgleichen** zeigt je Position die Differenz und den Stand: „stimmt“, „Abweichung: Stückzahl/Einstand“, „nur beim Broker“, „nur in VIPER-AI“ oder „unbekannt“ (Wertpapier nicht in den Stammdaten). Rundungen bis 0,02 gelten als gleich.

Darunter stehen **mögliche Doppelerfassungen**: Buchungen mit gleichem Wertpapier, gleicher Art, gleichem Tag, gleicher Stückzahl und gleichem Betrag, zum Beispiel einmal von Hand und einmal aus einer Datei erfasst. Zwei echte Teilausführungen sehen genauso aus; deshalb wird nur hingewiesen.

**Eine Abweichung beheben:** die fehlende Buchung unter [Transaktionen](transactions.md) erfassen, eine falsche korrigieren oder stornieren, oder den Cash oben als neuen Stand setzen. VIPER-AI erzeugt keine Ausgleichsbuchung.

> **Beispiel:** VIPER-AI zeigt 10 Stück mit 1.001 € Einstand, der Broker 9 Stück mit 1.001,50 €. Ergebnis: „Abweichung: Stückzahl, Einstand“, Differenz −1 Stück und +0,50 €. Meist fehlt ein Teilverkauf.
