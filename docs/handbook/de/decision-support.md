# Entscheidungsunterstützung

## Zweck und fachlicher Hintergrund

Vor einer langfristigen Anlageentscheidung wollen Sie mehrere Kandidaten sachlich nebeneinanderlegen. Die **Entscheidungsunterstützung** vergleicht zwei bis fünf selbst gewählte Wertpapiere in vier getrennten Dimensionen:

1. **Unternehmensqualität** (Wachstum, Margen, Bilanz, Cash Conversion)
2. **Bewertung** (Multiples und ihre Historie)
3. **Portfolio-Eignung** (Gewicht, Strategie, Korridore und Grenzen der [Depotstrategie](depot-strategy.md))
4. **Vorhandene Engine-Aktion**

Bewusst gibt es **keinen Gesamtscore, keine Rangfolge, keine neue Empfehlung und keine Positionsgröße**. Die Seite verdichtet nicht, sondern stellt die vorhandenen Fakten so dar, dass Sie selbst abwägen können.

## Oberfläche

![Vergleich](../images/decision-support.png)

1. **Wertpapiere vergleichen**
2. **Auswahl** (Strg/Umschalt für mehrere; die Reihenfolge der Auswahl bleibt)
3. **Vergleich anzeigen**
4. **Unternehmensqualität**: Datenstatus und Berichtsperiode je Wertpapier
5. **Engine-Aktion** mit Konfidenz

![Detail je Wertpapier](../images/decision-support-detail.png)

1. **Unternehmensqualität** mit allen Kennzahlen und Quelle
2. **Bewertung** mit Multiples und Kurs-Stichtag
3. **Portfolio-Eignung**: gehalten, Strategie, Marktwert, Depotanteil, Long-Term-Anteil, Allokationsstatus, Guardrails, Sektor/Korrelation
4. **Kauf als Szenario prüfen**: öffnet die [Portfolio-Konstruktion](construction.md) mit diesem Kauf
5. **Bestehende Engine-Aktion** mit Begründung

## Schritt für Schritt

1. Depot wählen (die Portfolio-Eignung gilt für dieses Depot und seine Strategie).
2. Zwei bis fünf Wertpapiere auswählen.
3. **Vergleich anzeigen**. Die Übersichtstabelle zeigt je Dimension den Status.
4. Die Detailkarten je Wertpapier lesen.
5. Für einen konkreten Kaufbetrag **Kauf als Szenario prüfen**: Dort sehen Sie, welche Grenzen der Kauf berühren würde.

## Kennzahlen, Berechnung und Datenquellen

| Dimension | Kennzahlen | Quelle |
|---|---|---|
| Unternehmensqualität | Umsatz- und Gewinnwachstum (Vorjahr), Brutto-, operative, Netto- und FCF-Marge, Nettofinanzverschuldung, Cash Conversion, Eigenkapitalrendite, Aktienanzahl und deren Veränderung, Trendbefunde | SEC EDGAR oder Investor-Relations-Berichte, jüngste Periode |
| Bewertung | KGV, KUV, KBV (Kurs/Buchwert), EV/Umsatz, EV/EBITDA, Kurs/FCF, FCF-Rendite; historische Stichtage | eigene Berechnung aus Kurs und TTM-Fundamentaldaten |
| Portfolio-Eignung | Depotanteil, Strategie, Long-Term-Anteil, Allokationsstatus gegen die Korridore, Guardrails, Sektor-/Korrelationsprüfung | Depot, [Depotstrategie](depot-strategy.md) |
| Engine-Aktion | Aktion, Konfidenz, Begründung | [Planner](planner.md) |

**Datenstatus** je Dimension: available (vollständig), partial (teilweise), insufficient, unavailable, stale (veraltet), not_applicable (zum Beispiel Fundamentaldaten eines ETFs).

## Ergebnisse richtig lesen

- **Getrennte Spalten:** Eine gute Bewertung gleicht schwache Qualität nicht aus und umgekehrt. Die Seite rechnet nichts gegeneinander auf.
- **Guardrails „WITHIN_TARGET_RANGE“:** Die Anteile des Depots liegen in den Korridoren. Andere Codes (zum Beispiel SWING_ALLOCATION_ABOVE_MAX) nennen die verletzte Grenze.
- **Sektor/Korrelation „NOT_ASSESSED“:** Ohne Kaufbetrag wird keine Sektor- oder Korrelationsprojektion berechnet. Dafür das Szenario nutzen.
- **Konfidenz der Engine** (0 bis 1): Datenqualität der Engine-Bewertung, nicht die Wahrscheinlichkeit eines Kursanstiegs.

## Beispiel

Vergleich ABP, SLSW und VCHP in Gesamt: Alle drei haben Qualität und Bewertung „available“ (Periode 30.09.2026), die Engine meldet für alle HOLD. Alpenblick Pharma (ABP) zeigt 71 % Bruttomarge, Nettocash, KGV 16,2 und 5,5 % FCF-Rendite; Depotanteil 13,5 %, Guardrails im Zielband. Voltchip (VCHP) hat das höhere Wachstum (31 %) und das niedrigere KGV (14,2), ist aber eine Swing-Position mit hohem Gewicht im Depot Wachstum. Ob ein Nachkauf von ABP passt, prüfen Sie mit **Kauf als Szenario prüfen**.

## Zusammenspiel mit anderen Funktionen

- Szenarien: [Portfolio-Konstruktion](construction.md).
- Thesen in Worten: [Intelligence](intelligence.md).
- Fundamentaldaten aktuell halten: [Aufgaben](tasks.md), [Stammdaten](masterdata.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| „Vergleich anzeigen“ ohne Ergebnis | Weniger als zwei oder mehr als fünf Werte gewählt | Auswahl anpassen |
| Qualität „unavailable“ | Keine Fundamentaldaten | SEC-CIK in den [Stammdaten](masterdata.md) ergänzen, Fundamentaldaten-Aufgabe |
| Bewertung „stale“ | Kurs oder Bericht veraltet | Marktdaten bzw. Fundamentaldaten aktualisieren |
| ETF ohne Qualität | not_applicable | Erwartet |
