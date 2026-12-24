# Investment-Review

## Zweck und fachlicher Hintergrund

Der **Investment-Review** schaut zurück: Wie gut waren die bisherigen Investmententscheidungen? Er rekonstruiert jede Entscheidung aus den Transaktionen (Erstkauf, Aufstockung, Teilverkauf, vollständiger Verkauf), stellt sie der damaligen Engine-Empfehlung und Analyse gegenüber, zeigt die Entwicklung der Thesen und die Performance und Ergebnisbeiträge je Position, Sektor und Strategie.

Zwei Dinge hält der Review strikt getrennt: die **Entscheidungsqualität** (war die Entscheidung gut vorbereitet?) und das **finanzielle Ergebnis** (hat sie Geld gebracht?). Eine gut begründete Entscheidung kann Geld verlieren und umgekehrt. Es gibt keinen Qualitätsscore, keine Gesamtnote und keine automatische Strategieänderung.

## Oberfläche

![Review](../images/review.png)

1. **Maßstab: Depotstrategie**: Rahmen des Depots wie im [Monitoring](monitoring.md)
2. **Historische Investmententscheidungen**: je Wertpapier Depot, Zustand (offen, abgeschlossen), Stück, erste Entscheidung, Bezug zur These

![Performance und Entscheidungsqualität](../images/review-performance.png)

1. **Performance und Ergebnisbeiträge**: Kennzahlen je Strategie, Ergebnis und Rendite je Position, Beitrag je Sektor
2. **Entscheidungsqualität**: Kriterien je Entscheidung

Dazwischen steht **Entwicklung der Investmentthesen**; am Ende folgen Abweichungen zwischen Empfehlung und Transaktion und Erkenntnisse mit Verweis auf den ursprünglichen Analysefall.

## Schritt für Schritt

1. Depot oder Gesamt wählen.
2. **Historische Investmententscheidungen** überfliegen: Welche Positionen sind offen, welche abgeschlossen?
3. **Performance**: Welche Positionen haben am meisten beigetragen oder gekostet? Wie schneiden Long-Term und Swing ab?
4. **Entscheidungsqualität**: Wie viele Entscheidungen hatten eine vorherige Analyse, eine Strategiezuordnung, eine geprüfte Bewertung?
5. **Wiederkehrende Muster** (ab drei Entscheidungen) als Anlass nehmen, das eigene Vorgehen zu prüfen.

## Kennzahlen, Berechnung und Datenquellen

### Performance je Position

| Spalte | Berechnung |
|---|---|
| Ergebnis EUR | Wertänderung − Nettozuflüsse + Dividenden netto im Zeitraum, also nach Gebühren und Steuern. Weil das realisierte Ergebnis vor Steuern steht, weicht das Ergebnis einer verkauften Position um die gezahlten Steuern davon ab |
| Kostenbasis EUR | Einstand der offenen Stücke |
| Realisiert | gespeichertes realisiertes Ergebnis der Position (EUR) |
| Unrealisiert | Marktwert − Kostenbasis |
| Dividenden netto | Dividenden nach Steuern und Gebühren |
| Währungseffekt | Anteil des Ergebnisses aus Wechselkursänderungen; „nicht verfügbar“, wenn nicht eindeutig bestimmbar |
| TWR % | zeitgewichtete Rendite der Position aus ihrer eigenen Depot-Historie |

Die Zahlungsströme enthalten Gebühren und Steuern; Fremdwährungsbeträge werden mit dem EZB-Kurs des Transaktionstags umgerechnet, Bewertungen mit dem EZB-Kurs des jeweiligen Tages.

### Kriterien der Entscheidungsqualität

| Kriterium | erfüllt, wenn |
|---|---|
| vorhandene_analyse | vor dem Entscheidungstag gab es eine abgeschlossene, zuordenbare Analyse |
| bewertungslage | die Bewertungskennzahlen zum Entscheidungszeitpunkt waren vollständig |
| strategiezuordnung | das Wertpapier hatte zum Entscheidungszeitpunkt eine Strategie |
| kampagnenstatus | eine Swing-Kampagne bestand (bei Long-Term: nicht zutreffend) |
| abweichung_zu_empfehlung | die Entscheidung entsprach der gespeicherten Empfehlung |
| thesenbelege | eine These mit Belegen war zugeordnet |

Status je Kriterium: **erfuellt**, **nicht_erfuellt**, **nicht_pruefbar** (Grundlage fehlt), **nicht_zutreffbar**. Wiederkehrende Muster: zum Beispiel „Käufe gegen die Empfehlung“, „Entscheidungen ohne vorhergehende Analyse“, „Käufe ohne Strategiezuordnung“; als wiederkehrend gilt ein Muster ab drei Entscheidungen.

## Ergebnisse richtig lesen

- **„nicht zuordenbar“** bei der These: Zum Entscheidungszeitpunkt gab es noch keine Analyse. Das ist bei älteren Entscheidungen normal.
- **Annahmen werden nie automatisch bestätigt oder widerlegt.** Der Review zeigt die gespeicherten Belege des ursprünglichen und des späteren Stands nebeneinander.
- **Ergebnis je Strategie** zeigt, ob Swing- oder Long-Term-Entscheidungen erfolgreicher waren; es ist kein Urteil über die Strategie selbst.
- **Abgeschlossene Positionen** haben Kostenbasis 0; ihr Ergebnis ist vollständig realisiert.

## Beispiel

Depot Wachstum: fünf Positionen, davon Hafenstadt Logistik (HSL) abgeschlossen mit +796 € Ergebnis und 24,6 % TWR. Kupferberg Minen (KBM) liegt bei −1.953 € (−51,4 %); auf Swing entfallen −2.447 €, auf Long-Term −317 €. Bei allen zehn Entscheidungen ist „strategiezuordnung“ erfüllt, „vorhandene_analyse“ dagegen nicht: Die Analysen wurden erst nach den Käufen erstellt. Das Muster „Entscheidungen ohne vorhergehende Analyse“ ist damit wiederkehrend.

## Zusammenspiel mit anderen Funktionen

- Grundlage: [Transaktionen](transactions.md) und [Import](import.md).
- Analysen und Thesen: [Intelligence](intelligence.md).
- Strategiezuordnung: [Portfolio](portfolio.md); Rahmen: [Depotstrategie](depot-strategy.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Währungseffekt „nicht verfügbar“ | Kursreihe oder EZB-Kurs am Transaktionstag fehlt bzw. Mischung von Buchungswährungen | Erwartet; die übrigen Werte bleiben gültig |
| TWR fehlt | Tage ohne Bewertung | Kurshistorie in den [Stammdaten](masterdata.md) prüfen |
| Entscheidungen fehlen | Transaktionen fehlen | [Transaktionen](transactions.md) ergänzen |
| Nach einer Korrektur andere Werte | Folgeberechnung | Erwartet: der Review rechnet aus der korrigierten Historie |
