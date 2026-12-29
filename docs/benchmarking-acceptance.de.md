# Abnahmebericht v1.13.0 – Portfolio Benchmarking

Stand: am 29.12.2026 zur Veröffentlichung freigegeben (Abnahmestand unten vor Commit und Release). Basis: v1.12.0 (`4b13ea7`). Kein Commit, Push, Release oder PROD-Update.

## Ergebnis

- `python -m unittest discover`: 165 Tests, alle bestanden.
- Installer gebaut: `dist/installer/VIPER-AI-Setup-v1.13.0.exe` (43,9 MB), SHA256 `9fdf26af314efce9be7a5c3571aa77b91e03798f417170a5ec4a6a750c5394b4`. Nicht installiert oder gestartet.
- MCP-Richtlinie: 38 Werkzeuge, davon 25 READ (neu: `get_benchmark`) und 13 ACTION.

## Fachliche Prüfpunkte

| Prüfpunkt | Nachweis |
|---|---|
| Unterschiedliche Benchmarks für zwei Depots, eigene für Gesamt | `tests/test_benchmarking.py` |
| Gleiche Rendite ergibt Differenz 0 | Test |
| Teilverkauf, Dividende, Fremdwährung in EUR | Test auf dem vorhandenen Attributions-Beispiel; bestehende Performance-Tests |
| Zusammengesetzte Benchmark, Rebalancing, Wechsel | Test mit Sollwerten 15,5 % und 26 % |
| Fehlende Kurse, Feiertag, Zuordnung am Wochenende | Tests |
| Drawdown, Erholung, Tracking Error, Beta | Test mit nachgerechneten Sollwerten |
| Bestehende Depotperformance | Bestehende Tests bestanden |
| Weboberfläche | Browser mit fiktiven Daten: Cockpit DE und EN, Speichern über das Formular, Kurzkontext auf Dashboard, Review, Monitoring, Intelligence und Chat |
| MCP-Werkzeug | Aufruf der Werkzeugfunktion und des Web-Lesewegs |
| Kursimport | Ein zugeordneter Index wird ausgewählt; keine Transaktion oder Position entsteht |

## In der Abnahme behobene Fehler

- Ein Feiertag der Referenz oder ein Zuordnungsdatum am Wochenende verhinderte den Vergleich. Jetzt gilt der gemeinsame Schlusskurs (höchstens sieben Tage), übersprungene Tage werden angezeigt.
- MAX schlug fehl, wenn die erste Buchung auf ein Wochenende fiel.
- Ein nicht gedeckter Zeitraum nannte den falschen Grund.
- Der Kurzkontext und die KI-Belege nutzten 1J und blieben bei jüngeren Zuordnungen leer. Sie nutzen jetzt MAX.
- `benchmarking.py` fehlte im Deploy-Manifest.

## Nicht geprüft

- Echter Indexabruf nur stichprobenartig: DAX auf einer Wegwerf-Datenbank angelegt (Symbol `GDAXI`, Yahoo-Symbol `^GDAXI`; `^` ist im Stammsymbol nicht zulässig), 65 Tageskurse in EUR vom 28.09. bis 29.12.2026 geladen, keine Transaktion. Weitere Indizes, ETF mit bereinigtem Kurs und Total-Return-Index sind nicht abgerufen.
- Kein Modelllauf mit Ollama, Basalt, OpenAI oder Anthropic.
- MCP nicht über den Serverprozess mit einem externen Client.
- Keine Prüfung an einer Kopie der Produktionsdatenbank.
- Die Browserprüfung nutzte eine Minimaldatenbank. Die Depotstrategie-Antwort war beim Test des Formulars simuliert; die vollständige Seite ist mit echten Strategiedaten noch anzusehen.
- Die Handbuch-Screenshots stammen von vor den oben genannten Korrekturen; gesichtet wurde nur das deutsche Cockpit-Bild.

## Fachliche Grenzen

- Keine Sharpe Ratio (keine risikofreie Reihe).
- Kein Cashbeitrag und keine relative Attribution (keine historischen Cashbestände und Indexgewichte).
- Rebalancing der Referenz ohne Kosten.

## Vor der Freigabe empfohlen

1. Auf einer Kopie der Produktionsdatenbank je Depot eine Benchmark zuordnen, Kurse laden und das Ergebnis ansehen.
2. Installer auf einem Testsystem installieren.
3. Danach Commit, Release und PROD-Update freigeben.
