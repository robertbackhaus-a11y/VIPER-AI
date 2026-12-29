# Transaktionen

## Zweck und fachlicher Hintergrund

Transaktionen sind die Grundlage aller Bestände, Einstände, realisierten Ergebnisse, Dividenden und Renditen. Die Seite **Transaktionen** zeigt alle gespeicherten Buchungen und erlaubt die **manuelle Erfassung** von Käufen, Verkäufen, Dividenden und Depotüberträgen sowie die **Korrektur** und den **Storno** bestehender Buchungen.

Erfasst werden nur Transaktionen, **die beim Broker tatsächlich ausgeführt wurden**. VIPER-AI ist mit keinem Broker verbunden und erteilt keine Order. Die manuelle Erfassung ergänzt den [Import](import.md): Sie eignet sich für einzelne Ausführungen, für Broker ohne Exportdatei und für Korrekturen.

Jede manuelle Buchung läuft durch dieselbe Verarbeitung wie ein Import: Wertpapier zuordnen, Duplikate erkennen, Bestand und Einstand nach dem Durchschnittskostenverfahren neu aufbauen, Strategie und Swing-Kampagne abgleichen. Es gibt keine zweite Rechenlogik.

## Oberfläche

![Transaktionsliste](../images/transactions.png)

1. **Suchfeld** für Symbol oder Name
2. **Filter** nach Art (Kauf, Verkauf, Dividende, Kosten, Einlieferung, Auslieferung)
3. **Transaktion erfassen**: öffnet das Erfassungsformular
4. **Art** der Buchung
5. **Herkunft**: „manuell“ (in VIPER-AI erfasst) oder „Import“ (aus einer Exportdatei)
6. **Depot** der Buchung

Ein Klick auf eine Zeile öffnet dieselbe Buchung zum **Korrigieren**.

![Erfassungsformular mit einem Teilverkauf in US-Dollar](../images/transaction-form.png)

1. **Art**: Kauf, Verkauf, Dividende oder Depotübertrag
2. **Wertpapier**: gehaltene und bekannte Wertpapiere; „Neues Wertpapier (ISIN eingeben)“ legt ein neues an
3. **Devisenkurs** (1 EUR = … Handelswährung); leer = Buchung in der Handelswährung
4. **Steuern** getrennt: KapESt, Soli, KiSt, Quellensteuer
5. **Nettobetrag (tatsächlich)** laut Abrechnung; leer = wird berechnet
6. **Auswirkung prüfen**: rechnet die Buchung durch, ohne zu speichern

![Auswirkung vor dem Speichern](../images/transaction-effect.png)

1. **Auswirkung prüfen** wurde ausgeführt
2. **Auswirkung (noch nicht gespeichert)**: Buchung, Umrechnung, Brutto, Gebühren, Steuern, Netto, Position vorher und nachher, realisiertes Ergebnis, Cash
3. **Speichern** ist erst jetzt möglich, und nur für genau die geprüften Werte

## Schritt für Schritt

### Kauf oder Verkauf erfassen

1. Oben das Depot wählen (es wird im Formular vorbelegt) und **Transaktion erfassen** anklicken.
2. **Art** wählen, **Depot** prüfen, **Wertpapier** wählen.
3. **Handelstag** eintragen (nicht in der Zukunft). Eine **Uhrzeit** ist nur nötig, wenn am selben Tag mehrere gleichartige Buchungen desselben Werts vorkommen.
4. **Stückzahl** und **Kurs** in Handelswährung eintragen. **Handelswährung** ist mit der Währung des Wertpapiers vorbelegt.
5. **Bruttobetrag** leer lassen (= Stück × Kurs) oder laut Abrechnung eintragen; er muss zu Stück × Kurs passen.
6. Bei Fremdwährung den **Devisenkurs** der Abrechnung eintragen (1 EUR = x USD). Die Buchung wird dann in Euro geführt.
7. **Gebühren** und **Steuern** (KapESt, Soli, KiSt, Quellensteuer) laut Abrechnung eintragen.
8. **Nettobetrag (tatsächlich)** laut Abrechnung eintragen. VIPER-AI prüft ihn gegen Brutto ± Gebühren ± Steuern (Toleranz 0,02).
9. Optional **Broker**, **Referenz** (zum Beispiel die Abrechnungsnummer) und **Notiz**.
10. Optional **Cash des Depots entsprechend anpassen**: Der neue Cash-Stand wird als neuer Kontostand gespeichert.
11. **Auswirkung prüfen**, Ergebnis lesen, dann **Speichern**.

Ändern Sie nach der Prüfung ein Feld, erscheint „Die Angaben haben sich geändert: bitte erneut prüfen“. Speichern ist erst nach einer neuen Prüfung wieder möglich.

### Neues Wertpapier beim Kauf

Wählen Sie „Neues Wertpapier (ISIN eingeben)“ und tragen Sie ISIN und Name ein. Die Prüfung meldet „Neues Wertpapier wird angelegt“. Hat die neue Position noch keine Strategie, wählen Sie unter **Strategie einer neuen Position** Long-Term oder Swing. Kurse gibt es erst nach dem nächsten Lauf der Marktdaten-Aufgabe oder nach einem Abruf in den [Stammdaten](masterdata.md).

### Dividende erfassen

Art **Dividende**, Wertpapier, Zahltag, **Bruttobetrag** der Dividende, einbehaltene Steuern (bei ausländischen Werten meist Quellensteuer plus KapESt und Soli auf den Rest) und den gutgeschriebenen **Nettobetrag**. Stückzahl und Kurs bleiben leer.

### Depotübertrag

Art **Depotübertrag**, Quelldepot (**Depot**), **Zieldepot**, Wertpapier und Stückzahl. VIPER-AI bucht eine Auslieferung im Quelldepot und eine Einlieferung im Zieldepot und überträgt den anteiligen Einstand. Es entsteht kein realisiertes Ergebnis und keine Cash-Bewegung. Die Prüfung zeigt beide Depots vorher und nachher.

### Korrigieren

1. Zeile in der Liste anklicken; das Formular öffnet sich mit den gespeicherten Werten.
2. Felder ändern, **Auswirkung prüfen**, **Speichern**.
3. Bestand, Einstand, realisierte Ergebnisse aller späteren Verkäufe und die Depothistorie werden neu berechnet. Die vorherigen Werte bleiben in der Buchung protokolliert.

Depot, Wertpapier und Art einer Buchung sind nicht änderbar; dafür stornieren und neu erfassen. Ist die Buchung mit einer Swing-Kampagne verknüpft, bleiben Stückzahl und Datum fest, damit die Kampagne stimmt; Kurs, Gebühren, Steuern und Notizen sind änderbar.

### Stornieren

Manuell erfasste Buchungen haben im Korrekturformular den Button **Stornieren**. Nach der Rückfrage wird die Buchung gelöscht (ein Depotübertrag mit seinem Gegenstück) und alles Folgende neu berechnet. Auf Wunsch wird auch der Cash-Stand zurückgesetzt. Importierte Buchungen werden nicht storniert, sondern korrigiert oder in der Quelle berichtigt, weil der nächste Import sie sonst zurückbrächte. Eine Buchung, die eine Swing-Kampagne eröffnet hat, wird erst nach Bearbeitung der Kampagne storniert.

### Mehrere Transaktionen auf einmal

![Mehrfacherfassung mit Prüfung je Zeile](../images/transactions-batch.png)

1. **Mehrere erfassen** öffnet eine Tabelle. **Depot** wählen (Pflicht), optional Broker und Währung für alle Zeilen.
2. Zeilen eintragen oder aus einer Tabellenkalkulation kopieren und in das Feld unter der Tabelle einfügen (Spalten wie in der Tabelle; eine Kopfzeile mit den Spaltennamen ist erlaubt). Art: Kauf, Verkauf, Dividende oder Anfangsbestand. Zahlen mit Dezimalkomma oder -punkt.
3. **Alle prüfen.** Jede Zeile wird auf einer Kopie gebucht; die Spalte **Prüfung** zeigt „ok“ oder den Fehler, darunter stehen die Positionen vorher und nachher.
4. Fehler korrigieren und erneut prüfen, dann **Alle buchen**: gebucht wird alles oder nichts. Scheitert eine Zeile erst beim Buchen, werden nur die Buchungen zurückgenommen; Kurse und Nachrichten, die eine geplante Aufgabe inzwischen geladen hat, bleiben.

Eine schon gebuchte Zeile (gleiches Wertpapier, Art, Tag, Stück und Betrag) wird abgelehnt, damit eine zweimal abgeschickte Tabelle nichts doppelt bucht. Eine gleich große zweite Teilausführung erfassen Sie einzeln mit Uhrzeit, Depotüberträge ebenfalls einzeln.

### Anfangsbestand übernehmen

Für ein bestehendes Depot ohne vollständige Kaufhistorie: Der Bestand wird zum **Übernahmestichtag** übernommen, ohne frühere Käufe zu erfinden.

1. **Transaktion erfassen** und als Art **Anfangsbestand (Übernahme)** wählen; Depot und Wertpapier wählen.
2. **Übernahmestichtag**, **Stückzahl** und **Einstandswert** oder **Ø Kaufkurs** laut Depotauszug eintragen. Fehlt eines, wird es aus dem anderen berechnet.
3. Optional das **ursprüngliche Kaufdatum** und den **Cash des Depots zum Stichtag** (einmal je Depot).
4. **Strategie** wählen (Pflicht). Bei Swing zusätzlich **Swing-Kampagne ab**, frühestens der Stichtag.
5. **Auswirkung prüfen**, dann **Speichern**.

Die Übernahme erscheint als „Anfangsbestand“. Rendite und [Investment-Review](review.md) zählen erst ab dem Stichtag: Der Bestand geht mit seinem Marktwert an diesem Tag ein, der Gewinn davor ist keine Rendite; der Einstand bleibt der eingetragene. Gibt es für den Stichtag keinen Kurs, bleibt die Rendite über diesen Tag unbekannt. Liegen im Depot schon Buchungen des Wertpapiers bis zum Stichtag, wird die Übernahme abgelehnt, damit nichts doppelt zählt. Zum Ändern stornieren und neu erfassen.

## Kennzahlen, Berechnung und Datenquellen

| Größe | Regel |
|---|---|
| Brutto (EUR) | Stück × Kurs in Handelswährung ÷ Devisenkurs |
| Kauf: Belastung | Brutto + Gebühren + Steuern |
| Verkauf: Gutschrift | Brutto − Gebühren − Steuern |
| Dividende: Gutschrift | Brutto − Steuern − Gebühren |
| Einstand nach Kauf | bisheriger Einstand + Brutto + Gebühren + Steuern (zum Beispiel Finanztransaktionssteuer) |
| Durchschnittspreis | Einstand ÷ Stück |
| Realisiertes Ergebnis eines Verkaufs | Brutto − Gebühren − Stück × Durchschnittspreis (vor Steuern) |
| Einstand nach Verkauf | bisheriger Einstand − Stück × Durchschnittspreis |
| Steuern gesamt | KapESt + Soli + KiSt + Quellensteuer |
| Cash nach Buchung | letzter Cash-Stand des Depots ± Netto (nur mit „Cash anpassen“) |

Steuern werden so gespeichert, wie sie auf der Abrechnung stehen; VIPER-AI berechnet sie nicht nach. Die Steuerschätzung des [Planners](planner.md) (26,375 % auf Gewinne) ist davon unabhängig.

## Ergebnisse richtig lesen

- **Position vorher → nachher** zeigt Stück, Einstand, Durchschnittspreis und realisiertes Ergebnis des Depots.
- **Durchschnittspreis bleibt beim Verkauf gleich.** Ein Verkauf mindert Stück und Einstand im selben Verhältnis.
- **Realisiertes Ergebnis vor Steuern:** Steuern mindern die Gutschrift, aber nicht das realisierte Ergebnis.
- **Warnung „würden … Stück abgehen, im Depot lagen aber nur …“:** Der Verkauf (auch eine Rückdatierung oder Korrektur) würde den Bestand an irgendeinem Tag negativ machen. Nichts wird gespeichert.
- **Cash „nur wenn ‚Cash anpassen‘ gewählt ist“:** Ohne Haken bleibt der Cash-Stand unverändert.

## Beispiel

Teilverkauf von Voltchip Semiconductor (VCHP) im Depot Wachstum am 22.12.2026: 20 Stück zu 112,50 USD, Devisenkurs 1,1750, Gebühren 4,90 €, KapESt 106,41 €, Soli 5,85 €, laut Abrechnung netto 1.797,73 €.

| Schritt | Wert |
|---|---|
| Brutto | 20 × 112,50 USD = 2.250,00 USD ÷ 1,1750 = 1.914,89 € |
| Steuern | 106,41 + 5,85 = 112,26 € |
| Netto | 1.914,89 − 4,90 − 112,26 = 1.797,73 € (passt zur Abrechnung) |
| Position vorher | 80 Stück, Einstand 5.937,41 €, Ø 74,22 € |
| Anteiliger Einstand | 20 × 74,22 = 1.484,35 € |
| Realisiertes Ergebnis | 1.914,89 − 4,90 − 1.484,35 = 425,64 € |
| Position nachher | 60 Stück, Einstand 4.453,06 €, Ø 74,22 € |
| Cash (mit Haken) | 9.200,00 € → 10.997,73 € |

Weitere typische Fälle:

- **Kauf:** 10 Stück zu 50,00 € plus 4,90 € Gebühren ergeben 504,90 € Belastung; der Einstand steigt um 504,90 €, der Durchschnittspreis der neuen Stücke ist 50,49 €.
- **Vollverkauf:** Stück und Einstand gehen auf 0; das gesamte Ergebnis wird realisiert, die Position erscheint im [Review](review.md) als abgeschlossen.
- **Dividende in USD:** 100,00 USD brutto, Kurs 1,10 = 90,91 €; 15 % Quellensteuer 13,64 €, KapESt 9,09 €, Soli 0,50 €; netto 67,68 €.
- **Depotübertrag:** 10 Stück ABP von Wachstum nach Vorsorge; Einstand 1.142,26 € wandert mit, kein Ergebnis.
- **Korrektur:** Ein Kauf wurde mit 4,90 € statt 9,90 € Gebühren erfasst. Nach der Korrektur steigt der Einstand um 5,00 €, das realisierte Ergebnis eines späteren Teilverkaufs sinkt anteilig.

## Zusammenspiel mit anderen Funktionen

- Bestände und Einstände: [Portfolio](portfolio.md), [Dashboard](dashboard.md).
- Cash und Reserve: [Depotstrategie](depot-strategy.md), [Planner](planner.md).
- Swing-Kampagnen: Ein Kauf oder Verkauf einer Swing-Position wird automatisch als Nachkauf oder Reduktion der offenen Kampagne erfasst. Ein vollständiger Verkauf schließt die Kampagne nicht automatisch (wie beim Import); schließen Sie sie mit `viper-ai run Manage-TradingSwingCampaigns.py`, bevor Sie dasselbe Wertpapier später neu als Swing kaufen.
- Rendite und Ergebnisbeiträge: [Review](review.md).
- Herkunft „Import“: [Import](import.md).

## Grenzen, typische Fehler und Lösungen

| Meldung | Bedeutung | Lösung |
|---|---|---|
| Der Handelstag liegt in der Zukunft | Nur ausgeführte Transaktionen | Ausführungstag eintragen |
| Bruttobetrag passt nicht zu Stückzahl × Kurs | Tippfehler oder Kurs in falscher Währung | Kurs in Handelswährung prüfen, Brutto leer lassen |
| Nettobetrag passt nicht zu Brutto ± Gebühren ± Steuern | Ein Betrag fehlt oder ist falsch | Abrechnung mit allen Steuerarten vergleichen |
| Die Position wird in EUR geführt … | Fremdwährung ohne Devisenkurs | Devisenkurs der Abrechnung eintragen |
| Ein Verkauf braucht ein Wertpapier, das im Depot liegt | Falsches Depot gewählt | Depot prüfen oder Übertrag erfassen |
| Für diesen Tag gibt es bereits zu viele gleichartige Buchungen | Gleicher Tag, gleiche Art | Uhrzeit angeben |
| Die neue Position hat noch keine Strategie | Erstkauf | Strategie im Formular wählen |
| Nur manuell erfasste Transaktionen können storniert werden | Importierte Buchung | Korrigieren oder in der Quelle berichtigen |
| … hat die Swing-Kampagne eröffnet … | Erste Buchung der Kampagne | Kampagne zuerst bearbeiten (`viper-ai run Manage-TradingSwingCampaigns.py`) |

Nicht unterstützt: Kapitalmaßnahmen außer Aktiensplits, eine eigene Steuerberechnung und FIFO-Lots.
