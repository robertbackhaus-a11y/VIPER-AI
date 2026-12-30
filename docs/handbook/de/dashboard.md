# Dashboard

## Zweck und fachlicher Hintergrund

Das Dashboard ist die Startseite. Es beantwortet auf einen Blick: Wie viel ist das Depot wert, was hat es gekostet, was wurde verdient, wie hat es sich entwickelt, wie ist es aufgeteilt, und sieht die Engine Handlungsbedarf? Alle Zahlen kommen aus derselben Bewertung, die auch Portfolio, Planner und Review verwenden.

## Oberfläche

![Dashboard](../images/dashboard.png)

1. **Depot-Umschalter** (Depot oder Gesamt)
2. **Hilfe** zu dieser Seite
3. **Neu berechnen**: Engine sofort neu rechnen
4. **Kennzahlenleiste**: Depotwert, Investiert (Einstand), Unrealisiert, Realisiert, Dividenden netto, Cash
5. **Depot- und Kapitalentwicklung**: Linien für Depotwert und investiertes Kapital
6. **Zeiträume** 1M, 3M, 6M, 1J, 3J, 5J, MAX mit den Kennzahlen des Zeitraums
7. **Allokation** mit den Reitern Position, Strategie und Sektoren
8. **Status** von Datenbank und Sprachmodell (Ollama, Basalt, OpenAI oder Anthropic)

Weiter unten folgen Top/Flop heute, beste und schwächste Positionen, die Positionstabelle und der Block der Engine:

![Planner und Engine auf dem Dashboard](../images/dashboard-engine.png)

1. **Planner (Simulation, keine Orders)**: Zahl der Aktionen je Art, geplante und zurückgestellte Einstiege, begrenzender Schutzmechanismus, benötigtes externes Kapital
2. **Portfolio laut Engine**: investierter Wert, Swing- und Long-Term-Anteil mit dem Zielband der [Depotstrategie](depot-strategy.md), Cash, External Funding, Allokationshinweise
3. **Hinweise**: Warnungen der Engine (zum Beispiel „Effective Exposure nicht beurteilt“)
4. **Positionen**: alle offenen Positionen mit Anteil, Tagesänderung und Ergebnis

## Schritt für Schritt

1. Wählen Sie oben das Depot oder **Gesamt**.
2. Lesen Sie die Kennzahlenleiste. Ein Klick auf **Herkunft** beim realisierten Ergebnis erklärt, woher der Wert stammt.
3. Wählen Sie einen Zeitraum im Chart. Darunter stehen Depotwert-Änderung, Nettozuflüsse, Dividenden, Ergebnis ohne Zuflüsse und die zeitgewichtete Rendite dieses Zeitraums.
4. Prüfen Sie die Allokation (Reiter Position, Strategie, Sektoren).
5. Scrollen Sie zum Block **Planner**. Steht dort eine Aktion (zum Beispiel „SELL 1“), öffnen Sie den [Planner](planner.md) für die Einzelheiten.
6. Nach neuen Transaktionen oder Kursen: **Neu berechnen**.

## Kennzahlen, Berechnung und Datenquellen

| Kennzahl | Berechnung |
|---|---|
| Depotwert | Summe aus Stück × letzter Kurs × EZB-Kurs für jede offene Position. Fehlt eine Bewertung, wird keine Summe gebildet. Tagesänderung: Veränderung gegenüber dem Vortag. |
| Investiert (Einstand) | Kostenbasis der offenen Positionen nach dem Durchschnittskostenverfahren (Kaufbetrag + Gebühren; bei Teilverkäufen anteilig reduziert) |
| Unrealisiert | Depotwert minus Einstand, absolut und in Prozent |
| Realisiert (gespeichert) | Summe der gespeicherten realisierten Ergebnisse aller Positionen (Verkaufserlös minus anteiliger Einstand minus Gebühren, vor Steuern) |
| Dividenden netto | Dividenden abzüglich einbehaltener Steuern und Gebühren |
| Cash | letzter erfasster Kontostand des Depots (Gesamt: Summe), mit Datum |
| Nettozuflüsse | Käufe (Betrag + Gebühren + Steuern) minus Verkäufe (Betrag − Gebühren − Steuern) im Zeitraum |
| Ergebnis ohne Zuflüsse | Depotwert-Änderung − Nettozuflüsse + Dividenden |
| Rendite (zeitgewichtet) | Tagesrenditen (Depotwert − Nettozufluss + Dividenden) / Depotwert des Vortags − 1, über den Zeitraum verkettet |

**Depotverlauf:** Die Transaktionen werden Tag für Tag nachgespielt. Der Wert eines Tages ist Stück × Schlusskurs × EZB-Kurs dieses Tages. Hat eine gehaltene Position an einem Tag keinen Kurs oder keinen höchstens 5 Tage alten EZB-Kurs, hat der Tag keinen Depotwert (Lücke im Chart). MAX beginnt am ersten vollständig bewerteten Tag. Datenquellen: Kurse von Yahoo Finance, Devisenkurse der EZB, Transaktionen aus Import und manueller Erfassung.

## Ergebnisse richtig lesen

- **Depotwert und Rendite sind verschiedene Kennzahlen.** Ein steigender Depotwert kann allein aus Einzahlungen stammen; die zeitgewichtete Rendite rechnet Zu- und Abflüsse heraus.
- **„Nicht berechenbar“** bei der Rendite heißt: Im Zeitraum fehlt an mindestens einem Tag ein vollständiger Depotwert. Nichts wird geschätzt.
- **Allokation nach Strategie** zeigt Long-Term, Swing, Taktisch und „Nicht zugeordnet“ als Anteil am bewerteten Depotwert, also an den Positionen mit EUR-Bewertung. Unter dem Diagramm stehen der Bezugswert und getrennt zwei Hinweise: wie viele Positionen keine EUR-Bewertung haben (sie fehlen im Diagramm) und wie vielen eine gültige Strategiezuordnung fehlt (sie erscheinen als „Nicht zugeordnet“ und werden nicht geraten). Liegt ein Anteil außerhalb des Zielbands der Depotstrategie, erscheint im Block „Portfolio laut Engine“ ein Allokationshinweis. Diese Anzeige ist reine Darstellung: Planner, Konstruktion, Monitoring und Risikoanalyse bleiben streng und melden die Allokation als nicht verfügbar, solange Bewertung oder Zuordnung unvollständig sind.
- **Der Planner-Block ist eine Simulation.** „SELL 1“ heißt: Die Engine würde nach den Regeln eine Position vollständig verkaufen. Es entsteht keine Order.
- **„Externes Kapital für den Plan: nicht nötig“** bedeutet: Alle geplanten Käufe passen in das Cash über der Reserve.

## Beispiel

In der Gesamtsicht der Demodaten steht ein Depotwert von 54.273 € bei einem Einstand von 53.576 €, also unrealisiert +696 € (+1,3 %). Der Zeitraum MAX zeigt +45.181 € Depotwert-Änderung, davon +45.123 € Nettozuflüsse: Der Wertzuwachs stammt fast vollständig aus Einzahlungen. Mit 2.085 € Dividenden ergibt sich ein Ergebnis ohne Zuflüsse von +2.143 €. Die zeitgewichtete Rendite ist dennoch −2,03 %, weil früh investierte Beträge Verluste erlitten haben und später hohe Beträge mit Gewinn hinzukamen.

Der Planner-Block meldet „SELL 1 · HOLD 7“: Die Swing-Position Kupferberg Minen (KBM) liegt 51 % unter ihrem Einstand und damit unter dem Stop-Loss der Depotstrategie.

## Zusammenspiel mit anderen Funktionen

- Kennzahlen und Positionen: wie im [Portfolio](portfolio.md).
- Planner-Block: Kurzfassung des [Planners](planner.md).
- Zielbänder und Reserve: aus der [Depotstrategie](depot-strategy.md).
- Sektoren der Allokation: aus [Sektoren](sectors.md) und [Stammdaten](masterdata.md).
- Neue Buchungen aus [Transaktionen](transactions.md) erscheinen nach „Neu berechnen“.

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Depotwert fehlt | Eine Position hat keinen aktuellen Kurs oder Devisenkurs | [Aufgaben](tasks.md): Marktdaten/FX-Kurse prüfen; [Stammdaten](masterdata.md): Yahoo-Symbol prüfen |
| Chart hat eine Lücke | An diesen Tagen fehlen Kurse einer gehaltenen Position | Kurshistorie in den Stammdaten neu abrufen |
| Cash veraltet | Kein neuer Cash-Stand erfasst | Bei manuellen Transaktionen „Cash anpassen“ nutzen |
| Planner zeigt alte Werte | Zwischengespeichertes Ergebnis (bis 60 s) | **Neu berechnen** |
| Realisiert weicht vom Broker ab | Broker rechnet FIFO, VIPER-AI das Durchschnittskostenverfahren | Erwartete Abweichung; siehe [Glossar](glossary.md) |
