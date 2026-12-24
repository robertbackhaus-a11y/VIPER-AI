# Planner / Aktionen

## Zweck und fachlicher Hintergrund

Der **Planner** ist die Handlungsübersicht der Engine. Er bewertet jede Position nach den Regeln ihrer Strategie (Long-Term oder Swing) und der [Depotstrategie](depot-strategy.md) und simuliert, was danach mit dem Kapital geschehen würde:

1. **Aktionen der bestehenden Positionen:** Verkaufen (SELL), teilweise verkaufen (TRIM), nachkaufen (ADD), kaufen (BUY), halten (HOLD).
2. **Kapital nach den Aktionen:** Verkaufserlöse nach geschätzter Steuer erhöhen das Cash.
3. **Einstiegsplan:** Kandidaten der Watchlist, die für einen Swing-Einstieg freigegeben sind (PROMOTE), werden bewertet, gereiht und mit einer Positionsgröße eingeplant, solange Cash, Reserve und Grenzen es zulassen.

Alles ist eine **Simulation**: keine Order, keine Buchung, keine Strategieänderung. Kein Sprachmodell ist beteiligt; die Regeln sind fest und nachvollziehbar.

## Oberfläche

![Planner](../images/planner.png)

1. **Status**: Planner-Status, Simulation (immer „Ja“), Orders erzeugt (immer „Nein“), Bewertungsdatum
2. **Aktionen der Engine**: Anzahl je Aktion und Hinweise zur Qualität der Planung
3. **Positionen und Kandidaten**: jede Position mit Strategie, Aktion, Bestand, Aktionsmenge, Priorität, Gründen, Plan-Block, Sektor- und Korrelationsdiagnose
4. **Neu berechnen**

Darunter folgen **Geplante Entries**, **Zurückgestellte Entries** und **Entry-Kandidaten (PROMOTE-Bewertung)**. **Eigene Varianten prüfen** öffnet die [Portfolio-Konstruktion](construction.md).

## Schritt für Schritt

1. Depot oder Gesamt wählen; der Planner rechnet mit der Strategie dieses Kontexts.
2. **Aktionen der Engine** lesen: Gibt es SELL, TRIM, ADD oder BUY?
3. In **Positionen und Kandidaten** die Zeilen mit Priorität P1 bis P5 prüfen. Der Mauszeiger auf einem Grund zeigt den technischen Code.
4. **Plan-Block** prüfen: Ein Eintrag heißt, dass ein Kauf zwar signalisiert, aber durch Kapital oder eine Grenze verhindert wird.
5. **Geplante Entries** prüfen: Wertpapier, Stückzahl, Betrag und welcher Teil aus externem Kapital käme.
6. Entscheiden Sie selbst. Führen Sie eine Order bei Ihrem Broker aus und erfassen Sie danach die Ausführung in [Transaktionen](transactions.md).

## Kennzahlen, Berechnung und Datenquellen

### Aktionen und Prioritäten

| Priorität | Aktion | Bedeutung |
|---|---|---|
| P1 | SELL | vollständiger Verkauf (Stop-Loss, Trendbruch, Swing-Höchsthaltedauer) |
| P2 | TRIM | Teilverkauf (Gewinnziel 1 oder 2 einer Swing-Position) |
| P3 | ADD | Nachkauf einer Swing-Position |
| P4 | BUY | Kauf |
| P5 | PROMOTE | Watchlist-Kandidat für einen Swing-Einstieg freigegeben |
| P6 | HOLD | halten |
| P7 | WATCH | beobachten oder Daten unzureichend |

### Swing-Regeln (Standardwerte, je Depot einstellbar)

| Regel | Berechnung |
|---|---|
| Stop-Loss | Kurs ≤ Einstand × (1 − 15 %) → SELL der ganzen Position |
| Gewinnziel 1 | Gewinn ≥ 20 % → TRIM von 25 % der ursprünglichen Stückzahl (abgerundet) |
| Gewinnziel 2 | Gewinn ≥ 25 % → TRIM bis insgesamt 75 % der ursprünglichen Stückzahl verkauft sind |
| Restposition | nach Gewinnziel 2 Trendsteuerung über SMA50/SMA200; nach 6 Monaten Kampagnendauer vollständiger Verkauf |
| Nachkauf | höchstens 25 % der ursprünglichen Stückzahl, höchstens 1 Nachkauf |

### Kapital und Steuerschätzung

- **Brutto-Erlös** eines SELL/TRIM = Menge × aktueller EUR-Kurs.
- **Geschätzte Steuer** = 26,375 % (25 % Kapitalertragsteuer + 5,5 % Soli darauf) auf den Gewinn gegenüber dem Durchschnittseinstand; Verluste ergeben 0 €. Verlusttopf und Freistellungsauftrag sind unbekannt und werden nicht angenommen; Gebühren werden nicht berücksichtigt.
- **Cash nach den Aktionen** = Cash + Netto-Erlöse. Die Planung nutzt die vorsichtige Sicht ohne Verlustverrechnung.
- **Einsetzbares Kapital** = Cash + Netto-Erlöse − Cash-Reserve, begrenzt durch die freie Swing-Kapazität.

### Einstiegsprüfung (PROMOTE-Kandidaten)

Reihenfolge der Prüfung, der erste zutreffende Status gilt:

| Status | Bedeutung |
|---|---|
| BLOCKED_EXISTING_POSITION | das Wertpapier wird bereits gehalten |
| BLOCKED_EXISTING_CAMPAIGN | es gibt schon eine offene Swing-Kampagne |
| BLOCKED_BY_DATA | Kurs, technische Daten oder Devisenkurs fehlen oder sind veraltet |
| WAIT_FOR_TRIGGER | Momentum-Score unter 20 oder Trendfilter verloren |
| BLOCKED_BY_ALLOCATION | Swing-Höchstwert, Cash-Reserve oder weniger als eine ganze Aktie |
| BLOCKED_BY_CONCENTRATION | Erstposition (10 %) oder Einzelwertgrenze (20 %) überschritten |
| ENTRY_READY | einstiegsbereit |

**Reihung:** Entry-Score = Momentum-Score × Datenqualität. **Positionsgröße:** der kleinste Wert aus Erstpositionsgrenze, Einzelwertgrenze, freier Swing-Kapazität und Cash über der Reserve, abgerundet auf ganze Stück. Nach jedem geplanten Einstieg wird neu gerechnet; ein niedrigerer Rang rückt nie in Restbeträge nach.

**Sektor- und Korrelationsschutz:** Der Sektor des Kandidaten darf nach dem Kauf die Sektorgrenze (Standard 30 %) nicht überschreiten (BLOCKED_BY_SECTOR_CONCENTRATION). Werte mit einer Korrelation der Tagesrenditen von mindestens 0,70 über bis zu 250 Handelstage (mindestens 120 gemeinsame Tage) bilden einen Cluster, der ebenfalls die Grenze einhalten muss (BLOCKED_BY_CORRELATION). Die **Einzelwertgrenze** gilt für die Firma inklusive ihres Anteils in gehaltenen ETFs (Effective Exposure).

**Externe Finanzierung** (nur wenn in der Depotstrategie erlaubt): hebt allein die Cash- und Reservegrenze auf. Alle anderen Grenzen bleiben. Der benötigte externe Betrag wird ausgewiesen, aber nicht gebucht.

Datenquellen: Positionen und Einstände, Kurse (Yahoo), EZB-Kurse, Cash, Strategiezuordnungen und Swing-Kampagnen, Watchlist, Sektorkarte, Depotstrategie.

## Ergebnisse richtig lesen

- **Hinweise unter „Aktionen der Engine“** sind keine Fehler, sondern benennen Grenzen der Planung: „Steuer nur geschätzt“, „Verlustverrechnung unbekannt“, „Gebühren nicht berücksichtigt“, „Sektor unbekannt (1)“ (ein Wert ohne Sektorzuordnung wird nicht gegen die Sektorgrenze geprüft), „Effective Exposure nicht beurteilt“ (ETF-Zusammensetzung fehlt oder ist älter als 120 Tage; dann gilt nur die direkte Einzelwertgrenze).
- **Begrenzung** auf dem [Dashboard](dashboard.md) nennt, was den Einstiegsplan beendet hat: Swing-Höchstwert erreicht, Cash-Reserve erreicht, Kapital erschöpft, alle Kandidaten eingeplant oder kein Einstieg geplant.
- **Gesamt** plant mit der zusammengesetzten Depotstrategie. Für die Entscheidung je Depot ein einzelnes Depot wählen.
- **Eine Aktion ist keine Empfehlung im Anlageberatungssinn**, sondern das Ergebnis fester Regeln auf Ihren Daten.

## Beispiel

Gesamtsicht der Demodaten: „SELL 1 · TRIM 0 · ADD 0 · BUY 0 · HOLD 7“. Die Zeile **KBM** (Kupferberg Minen, Swing, Depot Wachstum) zeigt SELL mit Priorität P1, Bestand 400, Aktionsmenge 400, Grund „Bestehende Position, Stop unterschritten“: Der Kurs von 4,61 € liegt 51 % unter dem Einstand von 9,49 €, weit unter dem Stop-Loss des Depots Wachstum (12 %).

Simulation des Erlöses: 400 × 4,61 € = 1.844 € brutto. Da ein Verlust entsteht, ist die geschätzte Steuer 0 €. Das Cash des Depots würde um 1.844 € steigen. Haben Sie bei Ihrem Broker verkauft, erfassen Sie die Ausführung in [Transaktionen](transactions.md); nach „Neu berechnen“ verschwindet die Aktion.

## Zusammenspiel mit anderen Funktionen

- Regeln und Grenzen: [Depotstrategie](depot-strategy.md).
- Kandidaten: [Watchlist](watchlist.md).
- Eigene Kauf- und Verkaufsvarianten durchrechnen: [Portfolio-Konstruktion](construction.md).
- Ein Wert im Detail: [Intelligence](intelligence.md), [Entscheidungsunterstützung](decision-support.md).
- Kurzfassung: [Dashboard](dashboard.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Planner-Status „nicht verfügbar“ | Engine-Fehler oder fehlende Daten | Hinweise lesen, [Aufgaben](tasks.md) prüfen |
| Viele „BLOCKED_BY_DATA“ | Kurse älter als 5 Tage oder weniger als 200 Kurstage | Marktdaten-Aufgabe laufen lassen; neue Werte brauchen Historie |
| Kein Einstieg trotz Cash | Reserve, Swing-Höchstwert oder Grenze | Begrenzung und Plan-Block lesen; [Depotstrategie](depot-strategy.md) prüfen |
| Swing-Position ohne TP/Stop | Keine offene Swing-Kampagne | Strategie im [Portfolio](portfolio.md) erneut auf Swing setzen oder Kampagne anlegen |
| Steuer weicht ab | Schätzung ohne Verlusttopf, FIFO und Freibetrag | Erwartet; maßgeblich ist die Abrechnung des Brokers |

Nicht modelliert: Gebühren, FIFO-Steuerlots, Verlusttopf, Freistellungsauftrag, Währungseffekte in der Korrelation.
