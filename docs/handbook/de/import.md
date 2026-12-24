# Import

## Zweck und fachlicher Hintergrund

Der **Import** übernimmt Transaktionen aus einer Exportdatei in ein Depot: aus dem Depot-Tracker Parqet oder aus einer CSV-Datei im kanonischen VIPER-Format (für jeden Broker, dessen Export Sie umformen). Er ist der schnellste Weg, eine vollständige Historie zu laden und regelmäßig nachzuführen. Für einzelne Ausführungen und Korrekturen gibt es die manuelle Erfassung in [Transaktionen](transactions.md); beide nutzen dieselbe Verarbeitung.

Der Import arbeitet in zwei Stufen: **Prüfen** schreibt nichts und zeigt genau, was ein Import ändern würde. **Importieren** schreibt genau diesen geprüften Stand, und nur, wenn sich die Datenbank seit der Prüfung nicht verändert hat.

## Oberfläche

![Import](../images/import.png)

1. **Kopf**: unterstützte Formate, Hinweis „Prüfen schreibt nichts“
2. **Prüfen**, danach **Importieren**

In der Zeile darüber wählen Sie **Datei**, **Depot** (Zieldepot), **Format** (Parqet-Export oder kanonisches CSV) und die Optionen **neue Wertpapiere anlegen** und **historische Zeilen einbeziehen**.

## Schritt für Schritt

1. Exportdatei beim Broker oder in Parqet erzeugen.
2. **Datei auswählen**, **Depot** und **Format** wählen.
3. Optionen setzen:
   - **neue Wertpapiere anlegen**, wenn die Datei Wertpapiere enthält, die VIPER-AI noch nicht kennt;
   - **historische Zeilen einbeziehen**, wenn ältere Transaktionen (vor der jüngsten gespeicherten) nachgeladen werden sollen.
4. **Prüfen.** Der Bericht zeigt neue Wertpapiere, neue und bereits vorhandene Transaktionen, Duplikate, Konflikte, übersprungene historische Zeilen, erwartete Positionsänderungen und offene Punkte.
5. **Offene Punkte entscheiden**, zum Beispiel die Strategie (Long-Term oder Swing) neuer Positionen oder das Entfernen einer in der Quelle gelöschten Transaktion. Jede Entscheidung verlangt eine neue Prüfung.
6. **Importieren** und bestätigen. Vorher wird die Datenbank gesichert.

## Kennzahlen, Berechnung und Datenquellen

| Klassifikation | Bedeutung |
|---|---|
| neu | wird eingefügt |
| DUPLICATE | dieselbe Transaktion (Wertpapier, Typ, Zeitpunkt, Stück, Preis, Betrag, Gebühren, Steuern, Währung, Broker) existiert bereits; wird übersprungen |
| CONFLICT | gleiche Transaktion mit abweichendem Wert; wird nie geschrieben, nur gemeldet |
| NEW_HISTORICAL | älter als die jüngste gespeicherte Transaktion; nur mit „historische Zeilen einbeziehen“ |
| SOURCE_TRANSACTION_REMOVED | in einem Parqet-Export fehlt eine früher importierte Transaktion; wird nur auf ausdrücklichen Wunsch entfernt |

Nach dem Import werden die Positionen der betroffenen Wertpapiere aus allen Transaktionen neu aufgebaut (Durchschnittskosten, Splits berücksichtigt), Strategien zugeordnet und offene Swing-Kampagnen mit neuen Käufen und Verkäufen abgeglichen. Die Sicherung liegt als `<Datenbank>.<format>-import-<Zeitstempel>.bak` neben der Datenbank.

Formate: kanonisches CSV (UTF-8, Komma oder Semikolon, Dezimalpunkt, ISO-Datum) und Parqet-Export (Semikolon, Dezimalkomma). Die Feldreferenz steht in der Importdokumentation des Repositorys (`docs/trading-import.de.md`).

## Ergebnisse richtig lesen

- **Dieselbe Datei zweimal** importiert fügt nichts ein: Alle Zeilen sind dann Duplikate.
- **Konflikte** sind fast immer Korrekturen in der Quelle. Prüfen Sie die Abweichung und korrigieren Sie die gespeicherte Transaktion bei Bedarf in [Transaktionen](transactions.md).
- **„Die Datenbank hat sich seit der Prüfung geändert“**: Es wurde nichts geschrieben; erneut prüfen.

## Beispiel

Sie exportieren aus Parqet das Depot Vorsorge (alle Transaktionen seit 2023). Die erste Prüfung in die leere Datenbank meldet 20 neue Transaktionen, 5 neue Positionen und den offenen Punkt „Strategie fehlt“ für fünf Wertpapiere. Sie wählen für alle Long-Term, prüfen erneut und importieren. Einen Monat später importieren Sie den neuen Export: 18 Duplikate, 2 neue Transaktionen (ein Kauf, eine Dividende).

## Zusammenspiel mit anderen Funktionen

- Gespeicherte Transaktionen, Korrektur, Storno: [Transaktionen](transactions.md) (importierte Buchungen tragen die Herkunft „Import“).
- Bestände und Ergebnisse: [Portfolio](portfolio.md), [Dashboard](dashboard.md), [Review](review.md).
- Neue Wertpapiere brauchen Kurse: [Stammdaten](masterdata.md), [Aufgaben](tasks.md).

## Grenzen, typische Fehler und Lösungen

| Meldung | Lösung |
|---|---|
| Wertpapier unbekannt | „neue Wertpapiere anlegen“ setzen oder Wertpapier vorher aufnehmen ([Watchlist](watchlist.md)) |
| Historische Zeilen übersprungen | „historische Zeilen einbeziehen“ setzen und erneut prüfen |
| Swing-Kampagne kann nicht initialisiert werden | Kampagne mit `viper-ai run Manage-TradingSwingCampaigns.py` anlegen |
| Datei nicht lesbar | Format (Parqet/kanonisch) und Trennzeichen prüfen |

Die Importdatei wird nur in den Einstellungsordner kopiert, damit die Prüfung sie lesen kann. Der Import startet nie eine Order.
