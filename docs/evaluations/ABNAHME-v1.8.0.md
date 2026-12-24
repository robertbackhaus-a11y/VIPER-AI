# Abnahme v1.8.0 – Handbuch, Depotstrategie und manuelle Transaktionen

**Stand:** 24.12.2026 · **Ausgangspunkt:** v1.7.2 (veröffentlicht, produktiv abgenommen) · **Umfang:** PM01–PM05 der Roadmap.
**Status:** fachliche und technische Abnahme vom Nutzer am 24.12.2026 angenommen (GO).

Alle Prüfungen liefen auf eigenen Datenbanken außerhalb des Repositorys: fiktive Demodaten für Handbuch und Screenshots, eine Kopie der
Produktionsdatenbank (gelesen über die SQLite-Backup-Schnittstelle, Quelle nur `mode=ro`) für die fachliche Abnahme. Jeder Server lief mit eigenem
`VIPER_TRADING_ROOT` und eigenem Einstellungsordner; die Produktionsinstallation wurde nicht verändert. Reale Werte stehen nicht in diesem Bericht.

## PM01 Handbuch

| Prüfung | Ergebnis |
|---|---|
| Vollständigkeit | je Sprache 21 Dateien: Übersicht, 18 Kapitel (ein Kapitel je Menüpunkt mit Detailansichten), Glossar, Fehlerbehebung; gleiche Dateinamen DE/EN |
| Kapitelaufbau | jedes Seitenkapitel: Zweck und Hintergrund, Oberfläche mit nummerierten Screenshots, Schritt für Schritt, Kennzahlen/Berechnung/Datenquellen, Ergebnisse lesen, Beispiel, Zusammenspiel, Grenzen und Fehler |
| Screenshots | 30 Bilder aus der Demo-Datenbank (Depots „Vorsorge“/„Wachstum“, fiktive Wertpapiere mit ISIN `XA…`), Markierungen passend zur Legende; Pfade auf eine Standardinstallation umgeschrieben |
| Faktenprüfung | Formeln, Schwellen und Meldungen gegen den Code; Beispielzahlen aus der Demo-Datenbank nachgerechnet (Teilverkauf VCHP: Brutto 1.914,89 €, Steuern 112,26 €, netto 1.797,73 €, realisiert 425,64 €) |
| Integration | Menüpunkt „Handbuch“, Hilfe-Knopf „?“ auf jeder Seite (alle 20 Ziele der Hilfe-Zuordnung haben ein Kapitel in beiden Sprachen), Suche, Umschalter DE/EN, Querverweise |
| Darstellung | alle 42 Seiten im Browser gerendert: keine fehlende Datei, kein fehlendes Bild, keine defekte interne Verknüpfung; Suche „stop loss“ findet 5 Abschnitte |
| Installer | `viper_ai/handbook` mit `de` (21), `en` (21), `images` (30) im Paket und in der Installer-Umgebung |

## PM02 Depotstrategie

Auf der Kopie der Produktionsdatenbank: Migration `Migrate-TradingDepotStrategy.py --write` (Tabelle leer angelegt), dann zwei unterschiedliche
Strategien über die Weboberfläche gespeichert.

| Parameter | Charlotte | Robert |
|---|---|---|
| Ziel / Horizont | Vermögensaufbau und Altersvorsorge, 15 Jahre | Überdurchschnittliches Wachstum, 10 Jahre |
| Long-Term / Swing | 70–90 % / 10–30 % | 40–70 % / 30–60 % |
| Reserve / externe Finanzierung | 8.000 € / Standard | 3.000 € / ja |
| Einzelwert / Sektor / Korrelation | 15 % / 30 % / Standard | 25 % / 40 % / 0,80 |
| Stop-Loss / TP1 / TP2 | 12 % / Standard / Standard | 18 % / 25 % / 35 % |

Ungültige Werte (Long-Term mindestens 90 % über höchstens 50 %) werden mit HTTP 422 und Grund abgelehnt, nichts gespeichert.

Nachweis der Verwendung (Abnahmeskript gegen die API, alle Prüfungen bestanden):

| Funktion | Nachweis je Depot |
|---|---|
| Planner / Kapitalallokation | Stop-Preis einer Swing-Position: mit eigenem Stop-Loss 12 % gegenüber Standard 15 % genau im Verhältnis 0,85/0,88; externe Finanzierung je Depot |
| Entscheidungsunterstützung | Portfolio-Eignung: Charlotte „WITHIN_TARGET_RANGE“, Robert „SWING_ALLOCATION_BELOW_MIN, LONG_TERM_ALLOCATION_ABOVE_MAX“ – Folge der verschiedenen Korridore |
| Portfolio-Konstruktion | Einzelwertgrenze 15 % / 25 %, Sektorgrenze 30 % / 40 %, Reserve 8.000 € / 3.000 € |
| Sektoren | Guard-Grenze 30 % / 40 % |
| Intelligence | Analysekontext (`gather`) enthält Ziel und Grenzen des jeweiligen Depots |
| Chat | Werkzeug `get_depot_strategy` liefert die Strategie des Depotkontexts |
| Monitoring / Review | Block „Maßstab: Depotstrategie“ und Exposure-Befunde gegen 15 % / 25 % |
| Gesamt | Reserve = 11.000 € (Summe); Einzelwertgrenze nach Depotwert gewichtet zwischen 15 und 25 % |

Die Strategiezuordnung einzelner Wertpapiere blieb unverändert. Ein Depot ohne eigene Werte zeigt überall die Standardwerte.

## PM03 Manuelle Transaktionen

Abnahmeskript gegen die API auf der Kopie (Depot Robert, ein dort nicht gehaltener US-Wert; Übertrag zwischen den Depots), Sollwerte vorab von Hand
gerechnet (Durchschnittskosten):

| Nr. | Fall | Sollwert | Ergebnis |
|---|---|---|---|
| 1 | Kauf 10 Stück zu 140 USD, Kurs 1,17, Gebühren 5 € | Brutto 1.196,58 €, netto 1.201,58 €, Ø 120,158 €; neue Swing-Kampagne | bestanden |
| 2 | Teilverkauf 4 zu 150 USD, Kurs 1,18, Gebühren 5 €, KapESt 5,71 €, Soli 0,31 € | realisiert 22,84 €, Rest 6 Stück, Ø unverändert | bestanden |
| 3 | Dividende 6 USD, Kurs 1,18, Quellensteuer 0,76 €, KapESt 0,51 €, Soli 0,03 € | netto 3,78 € | bestanden |
| 4 | Korrektur von Nr. 2: Gebühren 9,90 € statt 5 € | realisiert 17,94 € | bestanden |
| 5 | Vollverkauf 6 zu 155 USD, Kurs 1,18, Gebühren 5 € | realisiert 62,19 €, Position geschlossen | bestanden |
| 6 | Verkauf über den Bestand | abgelehnt (HTTP 422, Bestandsmeldung) | bestanden |
| 7 | Depotübertrag 3 Stück zwischen den Depots | Stück −3/+3, anteiliger Einstand wandert vollständig, kein realisiertes Ergebnis | bestanden |
| 8 | Storno der Dividende | Buchung entfernt | bestanden |

Folgeprüfungen: Investment-Review zeigt die geschlossene Position mit realisiert 80,13 € (17,94 + 62,19); das Ergebnis nach Steuern ist um die
gezahlten Steuern des Teilverkaufs niedriger (Definition im Handbuch beschrieben). Die Swing-Kampagne führt Eröffnung und beide Reduktionen; ein
Vollverkauf schließt sie wie beim Import nicht automatisch (im Handbuch beschrieben). Regressionstests `tests/test_depot_strategy_transactions.py`
mit nachvollziehbaren Sollwerten; gesamte Testsuite 84 Tests OK.

## Browserabnahme (Warm Paper)

Alle 19 Seiten (Dashboard bis Einstellungen, Handbuch-Übersicht und ein Kapitel) je Depot 1, Depot 2 und Gesamt auf der Kopie geöffnet: keine
Fehlermeldung auf der Seite, keine Konsolenfehler. Sichtprüfung der neuen Seiten (Depotstrategie, Erfassungsformular, Auswirkung, Handbuch) im
Warm-Paper-Design. Behobene Darstellungsfehler: rohe Befundcodes im Monitoring, `StrategyType.LONG_TERM` in der Sektorenübersicht, zeichenweise
umbrochene Werte in Übersichtslisten bei langen Bezeichnungen.

## PM05 Release-Vorbereitung

| Punkt | Stand |
|---|---|
| Version | `viper_ai.__version__` = 1.8.0 |
| Dokumentation | ROADMAP, README, CHANGELOG, ARCHITECTURE, `docs/web.de.md`/`web.en.md` aktualisiert |
| Installer | `installer\build-installer.ps1` (bestehendes Verfahren): `VIPER-AI-Setup-v1.8.0.exe` (37,1 MB) mit `SHA256SUMS.txt`, Importprüfung Version 1.8.0 |
| Migration beim PROD-Update | `viper-ai run Migrate-TradingDepotStrategy.py --write` (additiv, ohne Datenänderung) |

## Isolierte Testinstallation

Setup `VIPER-AI-Setup-v1.8.0.exe` still (`/VERYSILENT`, ohne Zusatzaufgaben) in einen Testordner mit Leerzeichen: Exit 0, `viper-ai-install.json` 1.8.0,
Handbuch im installierten Paket. Datenbank: Kopie der Produktionsdatenbank im Testordner; `viper-ai run Migrate-TradingDepotStrategy.py` (Probelauf, dann
`--write`) aus der installierten Version: Tabelle `depot_strategy` angelegt, 0 Zeilen, Feature-Version 1. Test-Weboberfläche der installierten Version
auf Port 8766 mit eigenem Runtime-Root und Einstellungsordner: Handbuch DE/EN (42 Seiten, alle Bilder), Strategien beider Depots speichern und
Nachweis der Verwendung, alle Buchungsfälle aus PM03 und alle Seiten je Depot ohne Fehler – dieselben Ergebnisse wie oben. Danach Registrierung
und Startmenü der PROD-Installation auf den Stand vorher zurückgesetzt, Einstellungsdatei und die sieben Aufgaben `Trading-*` unverändert (Export
vorher/nachher identisch), Testordner entfernt.

## GO/NO-GO

**GO für v1.8.0**, vom Nutzer am 24.12.2026 erteilt.

## Release-Durchführung (Freigabe erteilt, 24.12.2026)

| Nr. | Schritt | Ergebnis |
|---|---|---|
| 1 | Isolierte Testinstallation | siehe oben; Migration auf der Datenbankkopie erfolgreich, Handbuch und neue Funktionen aus der installierten Version geprüft, PROD-Registrierung, Startmenü, Einstellungen und Aufgaben unverändert |
| 2 | Commit und Integration | `546d565` „Release v1.8.0: Portfolio Management & Usability“, Autor/Committer Robert Backhaus, keine AI-Attribution; Fast-Forward `main`, Push `600414a..546d565` |
| 3 | Tag | annotierter Tag `v1.8.0` auf `546d565`, gepusht |
| 4 | Installer | `VIPER-AI-Setup-v1.8.0.exe` aus dem getaggten Stand, 37,1 MB, SHA256 `965e6cc991aa5c76b66fc49d9b3fd1d13a3a4ed8d917d1b51ea786f0e230fb8b` |
| 5 | GitHub Release | https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.8.0 mit Installer und `SHA256SUMS.txt` |
| 6 | PROD-Update | Weboberfläche als eigene Installation erkannt und beendet, `.venv` beiseite verschoben, Datensicherung `backup\update-1.8.0-*`, Setup Exit 0, keine Reste `*.update-old`; `viper-ai-install.json` 1.8.0 |
| 7 | Migration PROD | `Migrate-TradingDepotStrategy.py` Probelauf, dann `--write`: Tabelle `depot_strategy` angelegt (0 Zeilen, Feature-Version 1) |
| 8 | Abschlussprüfung | Weboberfläche neu gestartet, `/api/status` Version 1.8.0; alle Seiten je Depot 1, Depot 2 und Gesamt ohne Fehlermeldung und ohne Konsolenfehler; Handbuch DE/EN 42 Seiten mit allen Bildern, Suche; Depotstrategie beider Einzeldepots lesbar (Standardwerte, Stand gegenüber der Strategie); manuelle Transaktionen: Auswahl, Formular einer gespeicherten Transaktion und Vorschau ohne Schreiben, keine Buchung angelegt; alle Tabellen außer `depot_strategy` (neu) und `metadata` (Feature-Version) inhaltsgleich mit der Sicherung vor dem Update, Depotwerte, Kostenbasis und Periodenkennzahlen je Bereich vor und nach dem Update identisch; `PRAGMA integrity_check` ok, keine Fremdschlüsselverletzung; sieben Aufgaben `Trading-*` Ready, Definitionen unverändert, Programmpfade vorhanden |
