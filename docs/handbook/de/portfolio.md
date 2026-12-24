# Portfolio und Position

## Zweck und fachlicher Hintergrund

Die Seite **Portfolio** listet alle offenen Positionen des gewählten Depots (oder der Gesamtsicht) mit Kurs, Wert, Einstand, Ergebnis, Anteil und Strategie. Ein Klick auf eine Zeile öffnet die **Position** eines Wertpapiers mit Kursverlauf, Kennzahlen und allen Transaktionen. Hier legen Sie auch fest, ob ein Wertpapier im Depot als **Long-Term** (langfristige Anlage) oder **Swing** (zeitlich begrenzte Position mit Gewinnzielen und Stop-Loss) geführt wird. Diese Strategiezuordnung des Einzelwerts ist unabhängig von der [Depotstrategie](depot-strategy.md), die Ziele und Grenzen des ganzen Depots festlegt.

## Oberfläche

![Portfolio](../images/portfolio.png)

1. **Kopf**: Zahl der offenen Positionen, Bewertungsdatum, Hinweis „Strategie nur in einem Depot änderbar“
2. **Marktwert** je Position (Spalte sortierbar)
3. **Anteil** am investierten Wert des Depots
4. **Strategie** des Wertpapiers in diesem Depot (Long-Term, Swing; in Gesamt bei unterschiedlicher Zuordnung „Mixed“)
5. **Bewertung**: „OK“ oder der Grund, warum ein Wert nicht bewertet werden kann

Darüber stehen Depotwert, Einstandswert, Unrealisiert und der Swing-/Long-Term-Anteil.

![Position eines Wertpapiers](../images/position.png)

1. **Titel** mit Symbol, Name, ISIN, Art und Handelswährung
2. **Kursverlauf** (Tageskerzen in Handelswährung) mit Markierungen für Käufe und Verkäufe
3. **Position**: Stück, Kurs, Kurs in EUR, Marktwert, Einstand, Ergebnis, Anteil, Tagesänderung, Strategie, erste Transaktion
4. **Transaktionen** dieses Wertpapiers im gewählten Depot
5. **Stammdaten**: öffnet die [Stammdaten](masterdata.md) des Wertpapiers

## Schritt für Schritt

### Positionen prüfen

1. Depot wählen, **Portfolio** öffnen.
2. Spaltenkopf anklicken, um zu sortieren (zum Beispiel nach G/V %).
3. Spalte **Bewertung** prüfen: Alles außer „OK“ bedeutet, dass ein Kurs oder Devisenkurs fehlt; dann fehlt auch die Depotsumme.

### Strategie eines Wertpapiers ändern

1. Ein **einzelnes Depot** wählen (in Gesamt ist die Strategie nicht änderbar, weil sie je Depot gilt).
2. In der Spalte **Strategie** den neuen Wert wählen und die Rückfrage bestätigen.
3. Die Zuordnung gilt ab heute und nur für dieses Depot; frühere Zeiträume behalten die alte Zuordnung (wichtig für den [Review](review.md)).

Eine gehaltene Swing-Position braucht eine offene **Swing-Kampagne**: Sie ist die Bezugsmenge für Gewinnziele, Nachkäufe und den Stop-Loss. Beim Wechsel auf Swing startet VIPER-AI die Kampagne ab heute (Basis = Bestand vor heute zum Einstandskurs; spätere Käufe und Verkäufe werden abgeglichen). Beim Wechsel von Swing auf Long-Term wird die offene Kampagne zum Vortag abgeschlossen; es wird kein Verkauf gebucht. Lässt sich die Kampagne nicht eindeutig starten oder schließen, ändert VIPER-AI nichts. Eine Order entsteht in keinem Fall.

### Position öffnen

1. Zeile anklicken.
2. Im Kursverlauf mit dem Mausrad zoomen; die Marker zeigen Käufe (unten) und Verkäufe (oben).
3. Eine Transaktion korrigieren Sie auf der Seite [Transaktionen](transactions.md) (Zeile anklicken).

## Kennzahlen, Berechnung und Datenquellen

| Spalte | Bedeutung |
|---|---|
| Stück | aktueller Bestand im Depot (Gesamt: Summe der Depots) |
| Kurs | letzter Schlusskurs in Handelswährung |
| Marktwert | Stück × Kurs × EZB-Kurs (EUR) |
| Einstand | Kostenbasis nach Durchschnittskosten: Kaufbeträge + Gebühren; ein Verkauf mindert sie um Stück × Durchschnittspreis |
| G/V, G/V % | Marktwert − Einstand, bezogen auf den Einstand |
| Anteil | Marktwert / investierter Wert des Depots (ohne Cash) |
| Heute | Schlusskurs / Vortagesschluss − 1 in Handelswährung (ohne Währungseffekt) |

Swing-/Long-Term-Anteil: Summe der Marktwerte je Strategie geteilt durch den investierten Wert.

## Ergebnisse richtig lesen

- **Anteil ohne Cash:** Alle Gewichte beziehen sich auf den investierten Wert. Deshalb ändert ein Kauf Zähler und Nenner, Cash dagegen nicht.
- **Anteil in der Positionsansicht:** bezieht sich auf das gewählte Depot. In Gesamt ist derselbe Wert kleiner als in einem einzelnen Depot.
- **„Mixed“** in Gesamt: Das Wertpapier ist in einem Depot Long-Term, im anderen Swing. Die Aufteilung je Depot steht dahinter.
- **Kurs in USD, Werte in EUR:** Der Kursverlauf zeigt die Handelswährung, Marktwert und Einstand stehen in Euro.

## Beispiel

Silverline Software (SLSW) im Depot Wachstum: 23 Stück zu 116,95 USD, Kurs in EUR 98,74 €, Marktwert 2.271 €, Einstand 3.068 €, unrealisiert −797 € (−26,0 %). Die Transaktionsliste zeigt zwei Käufe (25 und 10 Stück) und einen Teilverkauf von 12 Stück. Der Durchschnittspreis der verbliebenen 23 Stück beträgt 3.068 € / 23 = 133,39 €.

## Zusammenspiel mit anderen Funktionen

- Neue oder korrigierte Buchungen: [Transaktionen](transactions.md).
- Ziele und Grenzen des Depots: [Depotstrategie](depot-strategy.md).
- Handlungsbedarf je Position: [Planner](planner.md).
- Analyse eines Werts: [Intelligence](intelligence.md).
- Stammdaten, Symbole und Sektor: [Stammdaten](masterdata.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Bewertung „nicht bewertet“ | Kein aktueller Kurs oder EZB-Kurs | Yahoo-Symbol in den [Stammdaten](masterdata.md) prüfen, Marktdaten-Aufgabe laufen lassen |
| Strategie-Auswahl fehlt | Gesamt gewählt | Ein einzelnes Depot wählen |
| Stückzahl falsch | Fehlende oder doppelte Transaktion | [Transaktionen](transactions.md) prüfen und korrigieren |
| Einstand weicht vom Broker ab | Broker nutzt FIFO-Lots, VIPER-AI Durchschnittskosten | Erwartet; Summe der Kosten ist gleich, die Verteilung auf Verkäufe unterscheidet sich |
| Kursverlauf leer | Keine Kurshistorie | In den [Stammdaten](masterdata.md) „Kurshistorie neu abrufen (prüfen)“ |
