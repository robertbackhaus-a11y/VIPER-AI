# Import

## Zweck und fachlicher Hintergrund

Der **Import** übernimmt Transaktionen aus einer Exportdatei in ein Depot: aus dem Depot-Tracker Parqet oder aus einer CSV-Datei im kanonischen VIPER-Format (für jeden Broker, dessen Export Sie umformen). Er ist der schnellste Weg, eine vollständige Historie zu laden und regelmäßig nachzuführen. Für einzelne Ausführungen und Korrekturen gibt es die manuelle Erfassung in [Transaktionen](transactions.md); beide nutzen dieselbe Verarbeitung.

Der Import arbeitet in zwei Stufen: **Prüfen** schreibt nichts und zeigt genau, was ein Import ändern würde. **Importieren** schreibt genau diesen geprüften Stand, und nur, wenn sich die Datenbank seit der Prüfung nicht verändert hat.

## Oberfläche

![Import](../images/import.png)

1. **Kopf**: unterstützte Formate, Hinweis „Prüfen schreibt nichts“
2. **Prüfen**, danach **Importieren**

In der Zeile darüber wählen Sie **Datei**, **Depot** (Zieldepot), **Format** (Parqet-Export, kanonisches CSV oder universelles CSV mit Feldzuordnung) und die Optionen **neue Wertpapiere anlegen** und **historische Zeilen einbeziehen**.

## Schritt für Schritt

1. Exportdatei beim Broker oder in Parqet erzeugen.
2. **Datei auswählen**, **Depot** und **Format** wählen.
3. Optionen setzen:
   - **neue Wertpapiere anlegen**, wenn die Datei Wertpapiere enthält, die VIPER-AI noch nicht kennt;
   - **historische Zeilen einbeziehen**, wenn ältere Transaktionen (vor der jüngsten gespeicherten) nachgeladen werden sollen.
4. **Prüfen.** Der Bericht zeigt neue Wertpapiere, neue und bereits vorhandene Transaktionen, Duplikate, Konflikte, übersprungene historische Zeilen, erwartete Positionsänderungen und offene Punkte.
5. **Offene Punkte entscheiden**, zum Beispiel die Strategie (Long-Term oder Swing) neuer Positionen oder das Entfernen einer in der Quelle gelöschten Transaktion. Jede Entscheidung verlangt eine neue Prüfung.
6. **Importieren** und bestätigen. Vorher wird die Datenbank gesichert.

### Beliebiges CSV mit Feldzuordnung

Für den Export eines Brokers, der weder Parqet noch das kanonische Format ist. VIPER-AI formt die Datei um; Prüfen und Importieren sind danach die gewohnten.

![Feldzuordnung eines Bank-Exports](../images/import-universal.png)

1. **Datei auswählen**, das **Depot** ausdrücklich wählen und als Format **Universelles CSV (Feldzuordnung)**.
2. **Datei analysieren.** Angezeigt werden die erkannte Zeichenkodierung und das Trennzeichen, das Datumsformat und die ersten Zeilen. Alles lässt sich ändern.
3. **Spaltenzuordnung** prüfen: welche Spalte Datum, Art, ISIN (oder WKN, Symbol, Name), Stück, Kurs, Betrag, Gebühren, Steuern, Devisenkurs, Nettobetrag, Währung, Broker, Referenz, Zieldepot und Notiz enthält. Fehlt eine Währungsspalte, eine Währung für alle Zeilen eintragen.
4. **Zahlenformat** je Spalte prüfen. Ist es nicht eindeutig, zum Beispiel wenn eine Spalte nur Werte wie `1.085` enthält, Dezimalpunkt oder Dezimalkomma wählen. VIPER-AI rät nicht.
5. **Transaktionsarten** zuordnen: Bekannte Bezeichnungen wie „Kauf“ oder „Dividende“ sind vorbelegt, unbekannte müssen Sie zuordnen oder „nicht importieren“ wählen. Einzahlungen, Auszahlungen, Splits, Bonusaktien, Zinsen und Stornos werden nie importiert: Cash und Splits gehören auf die Seite [Kapital](capital.md), ein Storno in [Transaktionen](transactions.md).
6. Optional **Als Profil speichern**; beim nächsten Export desselben Brokers **Profil laden**.
7. **Zuordnung anwenden.** Die Liste nennt jede Zeile, die nicht importiert wird, mit dem Grund. Eine fehlerhafte Zeile wird ausgelassen und hält die übrigen nicht auf.
8. Weiter mit **Prüfen** und **Importieren** wie oben.

Den Devisenkurs liest VIPER-AI als „1 EUR = Kurs × Handelswährung“, umschaltbar. Mit Devisenkurs werden Kurs und Betrag in EUR umgerechnet; Gebühren, Steuern und Nettobetrag gelten dann als EUR-Beträge, wie in der Transaktionsmaske. Ein Nettobetrag prüft den Bruttobetrag oder ergibt ihn, wenn der Betrag fehlt. Zeilen mit einem anderen Zieldepot werden ausgelassen; für sie dieselbe Datei mit jenem Depot importieren. Derselbe Import ein zweites Mal bucht nichts doppelt, und eine Transaktion, die in einer späteren Datei fehlt, wird nicht gelöscht. Eine Zeile, die das Depot schon enthält (gleiches Wertpapier, Art, Tag, Stück und Betrag, auch von Hand oder in der Tabelle erfasst), wird als „bereits gebucht“ ausgelassen.

**VIPER-CSV-Vorlage herunterladen** (oben rechts) liefert eine Datei im kanonischen Format mit fiktiven Beispielzeilen zum Ausfüllen.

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
