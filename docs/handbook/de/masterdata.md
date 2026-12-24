# Stammdaten

## Zweck und fachlicher Hintergrund

Stammdaten beschreiben ein Wertpapier: Name, ISIN, WKN, Börse, Handelswährung, Land, Branche, Sektor-Gruppe und die Symbole, unter denen Datenquellen es führen (Yahoo für Kurse, SEC-CIK für US-Fundamentaldaten, FMP). Fehlerhafte Stammdaten sind die häufigste Ursache fehlender Kurse, falscher Währungen und fehlender Fundamentaldaten. Die Seite **Stammdaten** zeigt Lücken und erlaubt kontrollierte Korrekturen mit Protokoll.

## Oberfläche

![Stammdaten-Übersicht](../images/masterdata.png)

1. **Wertpapiere mit Datenlücken** (gehalten oder auf der Watchlist); „alle aktiven Wertpapiere“ zeigt alle

![Stammdaten eines Wertpapiers](../images/masterdata-edit.png)

1. **Stammdaten bearbeiten**: Feld, aktueller Wert, Vorschlag mit Herkunft
2. **Vorschläge holen**: fragt Yahoo, ISIN-Dienste und SEC ab und füllt nur die Vorschlagsspalte
3. **Prüfen**, danach **Speichern**
4. **Kurshistorie**: Umfang der Kursreihe, Listing, „Kurshistorie neu abrufen (prüfen)“
5. **Änderungsprotokoll**: jede Änderung mit altem und neuem Wert

## Schritt für Schritt

1. Wertpapier in der Lückenliste anklicken (oder über **Stammdaten** auf der Position bzw. in der Watchlist).
2. **Vorschläge holen**. Einzelne Vorschläge oder **Alle Vorschläge übernehmen** ins Formular.
3. Werte prüfen und gegebenenfalls von Hand ändern. ISIN und Art sind nicht änderbar; sie bestimmen das Wertpapier.
4. **Prüfen**. Ein neues Yahoo-Symbol wird vorher abgerufen und eingeordnet: Korrektur, Symbolwechsel, anderes Listing oder anderes Wertpapier. Unklare Fälle werden mit Begründung blockiert. Eine neue SEC-CIK wird gegen die Tickerliste der SEC geprüft.
5. **Speichern** ist erst nach sauberer Prüfung möglich.
6. Bei „Kurshistorie nicht aktuell“ oder nach einem Listingwechsel: **Kurshistorie neu abrufen (prüfen)**. Die neue Reihe wird erst geprüft, dann in einem Schritt ersetzt.

## Kennzahlen, Berechnung und Datenquellen

| Lücke | Wirkung |
|---|---|
| Yahoo-Symbol fehlt | keine Kurse, keine Bewertung, kein Depotwert |
| Handelswährung fehlt oder falsch | falsche Umrechnung |
| SEC-CIK fehlt | keine SEC-Fundamentaldaten (nur US-Emittenten; sonst Investor-Relations-Berichte) |
| Sektor fehlt | keine Prüfung gegen die Sektorgrenze, Hinweis „Sektor unbekannt“ |
| Kurshistorie nicht aktuell | seit mehr als 5 Tagen kein Kurs; Wert gilt als veraltet |

Leere Symbol-, Börsen- und Währungsfelder füllt der Marktdaten-Task automatisch aus dem geprüften Yahoo-Listing (nur leere Felder). Einen von Yahoo gemeldeten Split, der eine Kursabweichung genau erklärt, lädt er selbst neu.

## Ergebnisse richtig lesen

- **Vorschlag (Herkunft)**: Nur ein Vorschlag; gespeichert wird nichts ohne Prüfen und Speichern.
- **Konflikt**: Wurden die Werte zwischenzeitlich geändert (zum Beispiel durch eine Aufgabe), zeigt die Seite den Konflikt; „Aktuelle Werte neu laden“.
- **Teilerfolg Sektor**: Wurde der Sektor nicht gespeichert, zeigt die Seite „Sektor erneut speichern“.

## Beispiel

Prairie Foods (PRFD), Silverline Software (SLSW) und Voltchip (VCHP) melden „SEC-CIK fehlt“, der Weltmarkt Index ETF (WMIX) „Sektor fehlt“. Für SLSW liefert „Vorschläge holen“ eine CIK aus der SEC-Tickerliste; nach Prüfen und Speichern lädt die Fundamentaldaten-Aufgabe am Sonntag die Quartalsberichte. Für den ETF ist „Sektor fehlt“ erwartet: ETFs werden über die Zusammensetzung (Look-through) zugeordnet, siehe [Sektoren](sectors.md).

## Zusammenspiel mit anderen Funktionen

- Kurse für [Portfolio](portfolio.md), [Dashboard](dashboard.md), [Planner](planner.md).
- Fundamentaldaten für [Entscheidungsunterstützung](decision-support.md), [Intelligence](intelligence.md), [Monitoring](monitoring.md).
- Sektoren für [Sektoren](sectors.md), [Portfolio-Konstruktion](construction.md) und die Sektorgrenze der [Depotstrategie](depot-strategy.md).

## Grenzen, typische Fehler und Lösungen

| Meldung | Lösung |
|---|---|
| „Migration fehlt“ oben auf der Seite | Prüfen geht, gespeichert wird nichts; `viper-ai run Migrate-TradingSecurityMasterAudit.py --write` |
| Yahoo-Symbol „anderes Wertpapier“ blockiert | Symbol gehört zu einem anderen Emittenten; korrektes Listing suchen |
| SEC-CIK „anderer Emittent“ | CIK passt nicht zum Ticker; nichts wurde gespeichert |
| Kursreihe nach Split falsch | „Kurshistorie neu abrufen (prüfen)“ |
