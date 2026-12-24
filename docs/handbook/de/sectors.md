# Sektoren

## Zweck und fachlicher Hintergrund

Konzentration ist eines der größten Risiken eines Privatdepots: Mehrere Aktien derselben Branche oder dieselbe Firma direkt und zusätzlich in einem ETF fallen oft gemeinsam. Die Seite **Sektoren** zeigt, wie sich das Depot auf Sektoren verteilt, einschließlich der Firmen innerhalb von ETFs (Look-through), und im Reiter **Einzelwertrisiko**, wie viel auf jede einzelne Firma entfällt. Die Seite ist nur lesend; sie ändert keine Grenze.

## Oberfläche

![Sektoren](../images/sectors.png)

1. **Reiter** Sektoren und **Einzelwertrisiko**
2. **Treemap**: Fläche = Marktwert, Farbe = Tagesperformance
3. **Überblick**: investierter Wert, direkt und über ETF-Look-through, zugeordnet und nicht zugeordnet, Look-through-Abdeckung, Sektor-Limit
4. **Sektoren**: Exposure je Sektor mit Guard-Status gegen die Sektorgrenze
5. **Positionen und Beiträge**: jede Position bzw. jeder ETF-Beitrag mit Sektor und Herkunft

Darunter steht die Tabelle **ETF-Look-through** mit Stand und Abdeckung jedes ETFs.

## Schritt für Schritt

1. Depot oder Gesamt wählen.
2. Treemap überfliegen: große Flächen = große Gewichte.
3. In **Sektoren** die Spalte **Guard / Limit** prüfen. „OK (Limit 30 %, frei 12 %)“ nennt den Abstand zur Grenze.
4. Bei „Nicht zugeordnet“: In **Positionen und Beiträge** nachsehen, welche Position betroffen ist, und den Sektor in den [Stammdaten](masterdata.md) oder der [Watchlist](watchlist.md) setzen.
5. Reiter **Einzelwertrisiko**: größte Firmen direkt, über ETFs und effektiv.

## Kennzahlen, Berechnung und Datenquellen

| Kennzahl | Berechnung |
|---|---|
| Exposure € / % | Marktwert je Sektor, Anteil am investierten Wert |
| Direkt | Positionen, die selbst einem Sektor zugeordnet sind |
| ETF-Look-through | Anteil eines ETFs je Sektor nach der Anbieter-Sektorverteilung bzw. den Holdings |
| ETF-Einzelfirmen | Firmen in ETFs mit bekanntem Sektor zählen in diesem Sektor |
| Guard / Limit | Sektorgrenze der [Depotstrategie](depot-strategy.md) (Gesamt: zusammengesetzt); „frei“ = Limit − Anteil |
| Tagesperformance | Kursänderung in Handelswährung ohne Währungseffekt |
| Effektives Einzelwertgewicht | direkte Position + Anteil derselben Firma in gehaltenen ETFs (+ andere Aktiengattungen desselben Emittenten) |

Quellen: Sektorkarte des Programms plus lokale Zuordnungen, ETF-Holdings und Sektorverteilungen der Anbieter (Aufgabe ETF-Daten, sonntags), Kurse und EZB-Kurse.

## Ergebnisse richtig lesen

- **Der Risk Guard des Planners wertet nur die direkte Zuordnung aus.** Der Look-through dient der Transparenz.
- **„Nicht zugeordnet“** wird nicht gegen das Limit geprüft („nicht bewertet“). Ein großer nicht zugeordneter Anteil schwächt den Schutz.
- **ETF ohne Holdings** bleibt eine unaufgelöste Position (Hinweis LOOKTHROUGH_NO_DATA). Dann ist auch die Effective Exposure „nicht beurteilt“.
- **Sektor-Limit 34 % in Gesamt**: zusammengesetzt aus 35 % (Vorsorge) und 30 % (Wachstum), gewichtet nach Depotwert.

## Beispiel

Gesamtsicht: Financials 16,7 %, Healthcare/Pharma 13,1 %, Semiconductors 12,2 % – alle unter dem Limit von 34 %. Der Weltmarkt Index ETF (31,4 %) ist nicht zugeordnet, weil für ihn keine Holdings vorliegen. Im Depot Wachstum allein liegt Semiconductors dagegen bei 53,6 % und damit über der Grenze von 30 %; die [Portfolio-Konstruktion](construction.md) meldet dort einen Befund.

## Zusammenspiel mit anderen Funktionen

- Grenzen: [Depotstrategie](depot-strategy.md).
- Prüfung neuer Käufe: [Planner](planner.md), [Portfolio-Konstruktion](construction.md).
- Sektorzuordnung: [Stammdaten](masterdata.md), [Watchlist](watchlist.md).
- ETF-Daten: [Aufgaben](tasks.md) (ETF-Daten).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| ETF „keine Daten“ | Keine Holdings für diese ISIN | Aufgabe ETF-Daten prüfen; manche Anbieter veröffentlichen keine |
| Look-through veraltet | Holdings älter als 120 Tage | ETF-Daten aktualisieren |
| Sektor „Nicht zugeordnet“ | Symbol nicht in der Sektorkarte | Sektor-Gruppe in den [Stammdaten](masterdata.md) setzen |

Die Sektorkarte ist grob (14 Gruppen) und statisch; Unterbranchen werden nicht unterschieden.
