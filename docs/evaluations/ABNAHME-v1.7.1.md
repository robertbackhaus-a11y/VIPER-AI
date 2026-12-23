# Abnahme v1.7.1 – Code Quality & Financial Correctness

**Stand:** 23.12.2026 · **Baseline:** v1.7.0 (`a89ab45`) · **Grundlage:** Audit-Bericht „VIPER-AI Code Quality Audit v1.6.0–v1.7.0“, Befunde F-01–F-20.
**Status:** abgenommen am 23.12.2026 (GO); Restpunkte F-11, F-15, F-17, F-18 akzeptiert und in der ROADMAP vorgemerkt.

Prüfgrundlage: synthetische In-Memory-Fixtures der Tests (Sollwerte unabhängig von Hand hergeleitet) und eine bereits vorhandene Kopie einer
früheren Produktions-DB-Kopie, nur lesend, für die Laufzeitmessung. Gegen die Produktionsdatenbank und die Produktionsinstallation wurde nichts ausgeführt.
Dieses Dokument enthält keine Portfoliozahlen; alle Beträge stammen aus den fiktiven Fixtures.

## Befundmatrix

| Befund | Status | Umsetzung | Nachweis | Restproblem |
|---|---|---|---|---|
| F-01 Zeitfenster/Limit zerstören die Rekonstruktion | BEHOBEN | `_sequence` wiederholt die gesamte Historie je Depot und Wertpapier; `since`/`until` wählen nur die Ausgabe, `limit` begrenzt Wertpapiere, nicht Transaktionen | Repro vorher `since`: abgeschlossen, −25 Stück; `limit=3`: −15. Nachher in beiden Fällen offen, 5 Stück; `PositionReconstructionTest` | – |
| F-02 Transfers und Splits ignoriert | BEHOBEN | Wiederverwendung `transaction_import.apply_cost_basis` und `corporate_actions.cumulative_split_factor`; neue Arten `transfer`, `verkauf_ohne_bestand`, Zustand `uebertragen`; keine negativen Stückzahlen | Repro vorher TRANSFERIN 10 + SELL 4 → vollständiger Verkauf, −4. Nachher Teilverkauf, 6; Split- und Überverkaufstest | – |
| F-03 Fremdwährung als EUR ausgegeben | BEHOBEN | Kostenbasis aus der Depot-Historie (je Kauf zum EZB-Kurs des Tages); gespeichertes Realisiertes nur als EUR, wenn in EUR gespeichert, sonst `realized_local`/`realized_currency` und Datenlücke | Sollwert Kostenbasis 500 EUR bei 2 USD/EUR (vorher 1.000); Realisiertes `null` + 200 USD (vorher 200 „EUR“) | Realisiertes in Fremdwährung ohne Lot-Historie nicht in EUR umrechenbar (ausgewiesen) |
| F-04 Währungseffekt falsch | BEHOBEN | Effekt nur für die offene Restposition: EUR-Marktwert minus Marktwert in Handelswährung zum durchschnittlichen Einstiegskurs; sonst `null` mit Grund | Konstanter Kurs: 0,0 (vorher −180,61); wechselnder Kurs: 62,5 (Sollwert) | Für in EUR gekaufte Fremdwährungstitel „nicht verfügbar“ (ROADMAP, zurückgestellt) |
| F-05 Tage ohne Kursbalken | BEHOBEN | Positionsperformance = `portfolio_history.portfolio_history()` der Einzelposition; Nullpunkt am Vortag des ersten Kaufs; Flows an Nicht-Handelstagen bleiben erhalten | Ergebnis mit Dividende vom Nicht-Handelstag 362,5 (vorher 350,0); Sonntagskauf: Ergebnis 25,0 (vorher `None`) | – |
| F-06 Konsolidierte Sicht doppelt | BEHOBEN | Gespeicherte Werte je (Depot, Wertpapier), Kostenbasis aus der Depot-Historie je Depot | Repro vorher je Depotzeile 200/1.500; nachher Kostenbasis 500 / 250 je Depot; Test konsolidiert | – |
| F-07 Annahmenstatus irreführend | BEHOBEN | Annahmen immer `nicht ueberpruefbar` mit Grund; gespeicherte Belege beider Stände nebeneinander; keine Evidenz-Engine | Repro vorher unbelegte Annahme → `bestaetigt`; nachher `nicht ueberpruefbar`; `AssumptionStatusTest` | – |
| F-08 FAILED/RUNNING als Analyse | BEHOBEN | Nur `FINISHED` (DONE, INSUFFICIENT_DATA), verfügbar am Transaktionstag (finished_at), depotpassend oder depotneutral (gekennzeichnet), letzter passender Fall | Repro vorher FAILED-Fall zuordenbar; nachher der vorhergehende DONE-Fall; `AnalysisCaseStatusTest` | – |
| F-09 Memo-Schlüssel ohne Wertpapier | BEHOBEN | Zusammensetzung je (as_of, Kontext) memoisiert, wertpapierspezifischer Teil je Aufruf abgeleitet; Kontext in den Memo-Schlüsseln | `RunMemoTest` (zwei Wertpapiere, eigene Gewichte und Cluster) | – |
| F-10 Thesenentwicklung doppelt, gather je Wertpapier | BEHOBEN | Einmal je Cockpit, nur gehandelte Titel, `current_fingerprint` ohne `gather`, `get_case(steps=False)`, ganzes Cockpit in `run_memo` | thesis_development 2 → 1 je Aufruf, `gather` 12 → 0, Orchestrator 24 → 1 | – |
| F-11 Große, redundante Antworten | TEILWEISE BEHOBEN | Strategiekontext als IDs/Zähler; Qualitätskriterien im Cockpit ohne Belegkopie; Musterbelege als Referenz; Abweichungsliste nur mit zuordenbarem Fall; `security_id` in beiden Werkzeugen; Beschreibungen getrennt (Entscheidungsverlauf vs. Gesamt-Review) | Cockpit Gesamt 1,38 MB → 0,80 MB; ein Wertpapier < 10 KB; `get_investment_review` Gesamt 397 KB → 325 KB | Gesamtsicht bleibt groß, weil sie die vollständige Historie aller Wertpapiere enthält; für Agenten `security_id` empfohlen |
| F-12 Sektor aus `security.industry` | BEHOBEN | `sector_assignment.resolve(read_layers(), listing_key(...))`, sonst „nicht zugeordnet“ | Test mit gepatchter Sektorkarte | – |
| F-13 Links mit Wertpapier-ID | BEHOBEN | `#/analysis/<case_id>` in Review und Monitoring (Backend und `monitoring.js`), ohne Fall `#/intelligence` | Tests Review und Monitoring; Browserprüfung der Review-Ansicht (Links auf Fall-IDs) | – |
| F-14 Monitoring berechnet mehrfach | BEHOBEN | `triggers()` übernimmt IM01/IM02-Zeilen desselben Laufs, `summarize(rows)` statt zweitem `triggers()` | Test ohne Neuberechnung; Monitoring Gesamt 15,99 s → 7,74 s | Restlaufzeit in Orchestrator/Snapshot der Engine |
| F-15 Monolithische Tendenz | ZURÜCKGESTELLT | Keine Aufteilung von `investment_review.py`, keine Paketierung | Begründung in ROADMAP v1.7.1 | Modul ca. 1.075 Zeilen |
| F-16 Stille Währungsausschlüsse | BEHOBEN | Holdings: `realized_excluded` je Währung, Dividenden zum Kurs des Zahltags, `dividends_unconverted`; Depot-Historie: fehlender Kurs → unbekannt und benannt (`fx_missing`, `unconverted_transactions`), `performance()` dann nicht verfügbar mit Grund | `DepotHistoryCurrencyTest` | – |
| F-17 Testbasis | TEILWEISE BEHOBEN | Gezielte Regressionstests mit unabhängigen Sollwerten für alle reproduzierten Fehler; zwei fehlerfestschreibende Tests korrigiert | 56 → 81 Tests, alle OK | Kernmodule (`fx_resolver`, `analysis_engine` u. a.) weiterhin ohne eigene Tests – bewusst keine Testkampagne |
| F-18 Verträge, tote Pfade | TEILWEISE BEHOBEN | `gegenrichtung`; `depotneutral` statt „depotscharf“ für NULL; `limit`-Semantik vereinheitlicht und dokumentiert; ungenutzter Faktor entfernt; `review_cockpit.main` öffnet wie `investment_review.main` | Tests, CHANGELOG | Helferduplikate `_num`, `_day`, `_default_db` (kosmetisch) |
| F-19 Doppelte Fingerprint-Abfragen, Datumsfilter | BEHOBEN | `staleness()` über `fingerprint()`; News/Events als Spaltenbereich `>= start AND < Folgetag` | Testsuite thesis_monitor/viper_reasoning | – |
| F-20 Unterschiedliche Flow-Definitionen | BEHOBEN | Review nutzt die Depot-Historie (`_cash` mit Gebühren, Steuern, Transfers, Nettodividende) | Test: Review-Ergebnis = Depot-Historie mit Gebühren/Steuern (20,0) | – |

## Vorher/Nachher der Audit-Reproduktion (fiktive Fixtures)

| Fall | v1.7.0 | v1.7.1 |
|---|---|---|
| F-01 `since=2026-04-01` | abgeschlossen, −25 Stück | offen, 5 Stück |
| F-01 `limit=3` | abgeschlossen, −15 Stück | offen, 5 Stück |
| F-02 Transfer 10, Verkauf 4 | vollständiger Verkauf, −4 | Teilverkauf, 6 |
| F-03 USD-Position, 2 USD/EUR | realisiert 200 „EUR“, Kostenbasis 1.000 | realisiert `null` (200 USD), Kostenbasis 500 |
| F-04 konstanter Kurs | Währungseffekt −180,61 | 0,0 |
| F-05 Dividende an Nicht-Handelstag / Sonntagskauf | 350,0 / `None` | 362,5 / 25,0 |
| F-06 zwei Depots | je Zeile 200 / 1.500 | Kostenbasis 500 / 250 je Depot |
| F-07 unbelegte Annahme | bestaetigt | nicht ueberpruefbar |
| F-08 FAILED-Fall vor Wiedereinstieg | FAILED als Basis | letzter DONE-Fall |

## Laufzeit und Antwortgröße

Kopie einer früheren Produktions-DB-Kopie, nur lesend, System-Python, Median aus 3 Läufen je Aufruf.

| Aufruf | v1.7.0 | v1.7.1 | Aufrufe je Lauf (vorher → nachher) |
|---|---|---|---|
| Review-Cockpit Gesamt | 6,98 s, 1,38 MB | 0,98 s, 0,80 MB | gather 12 → 0, Snapshot 3.720 → 104, Orchestrator 24 → 1 |
| Review-Cockpit Depot 1 | 5,15 s, 1,32 MB | 0,63 s, 0,76 MB | Snapshot 3.168 → 101 |
| Review-Cockpit Depot 2 | 0,78 s, 63 KB | 0,46 s, 52 KB | Snapshot 388 → 71 |
| Monitoring-Cockpit Gesamt | 15,99 s | 7,74 s | gather 21 → 0, Snapshot 1.234 → 244, Orchestrator 8 → 1 |
| Monitoring-Cockpit Depot 1 | 15,57 s | 7,80 s | Snapshot 1.092 → 211 |
| Monitoring-Cockpit Depot 2 | 1,16 s | 1,13 s | unverändert |

## Schnittstellenänderungen (API/MCP)

- `get_investment_review`, `get_investment_review_cockpit`: neuer Parameter `security_id`; `limit` = Höchstzahl der Wertpapiere (vorher Transaktionen).
- `investment_review.review()` enthält keine `thesis_development` mehr (Block des Cockpits).
- Vertragswert `gegenreichtung` → `gegenrichtung`.
- Neue Ereignisarten `transfer`, `verkauf_ohne_bestand`; neuer Zustand `uebertragen`; Felder `shares_at_window_start`, `cost_basis_local`, `cost_basis_currency`, `first_position_date`.
- Strategiekontext je Ereignis kompakt: Zuordnung {id, strategy_type, effective_from, source}, Kampagne {id, status, opened_at}, `campaign_events` als Anzahl.
- Annahmen: `status` immer `nicht ueberpruefbar`, `reason`, `evidence` beider Stände; kein `bestaetigt`/`widerlegt`, kein `changed_keys`.
- Performance je Position: `realized_eur` `null` bei Fremdwährung (`realized_local`, `realized_currency`), `fx_effect_eur` `null` mit `fx_effect_basis`, `cost_basis_eur` aus der Depot-Historie, Sektor aus der Sektorzuordnung.
- Cockpit: `quality.decisions[].criteria` nur Kriterium und Status, Belege im Block `decisions`; `quality.decisions[]` ohne `data_gaps`; Musterbelege {date, symbol, transaction_id}; `deviations` = {counts, rows}, Zeilen nur mit zuordenbarem Fall.
- Links: `analysis` = `#/analysis/<case_id>` bzw. `#/intelligence`, zusätzlich `case_id`/`case_ids`.
- `portfolio_history.holdings().totals`: `realized_excluded`, `dividends_unconverted`; Dividenden zum Kurs des Zahltags. `portfolio_history()`: Parameter `security_id`, `portfolio_id`; je Punkt `fx_missing`; `unconverted_transactions`. `performance()`: `available: false`, wenn ein Tag mit Zahlungen keinen EUR-Kurs hat.
- `transactions(limit=None)` liest alle Zeilen; `analysis_store.get_case(..., steps=True)`; `sector_assignment.listing_key(..., index=None)`; `viper_reasoning.engine_action()`, `current_fingerprint()`; `revaluation_trigger.triggers(thesis_rows=, fundamental_rows=)`, `summarize()`.

## Prüfungen

- `python -I -m unittest discover -s tests -t .`: 81 Tests, OK (Baseline 56).
- Audit-Reproduktion gegen v1.7.0 und v1.7.1 (Tabelle oben).
- MCP-Fassade: beide Review-Werkzeuge mit und ohne `security_id` gegen die Demo-DB aufgerufen, ohne Fehler.
- Web: Review-Ansicht mit der Cockpit-Antwort gerendert, alle acht Blöcke, keine Konsolenfehler, Analyse-Links auf Fall-IDs; `node --check` für `review.js` und `monitoring.js`.
- v1.6.0-Funktionen: Testsuiten thesis_monitor, fundamental_monitor, portfolio_monitor, event_monitor, revaluation_trigger und monitoring_cockpit grün; Monitoring-Cockpit liefert für alle drei Bereiche dieselben Blöcke (Antwortgröße unverändert).

## GO/NO-GO

**GO für v1.7.1**, vom Nutzer am 23.12.2026 erteilt. Offene Punkte sind dokumentiert und zurückgestellt (ROADMAP v1.7.1), keiner davon erzeugt falsche Werte: nicht bestimmbare Größen werden als „nicht verfügbar“ mit Grund ausgewiesen.

## Release-Durchführung (Freigabe erteilt, 23.12.2026)

| Nr. | Schritt | Ergebnis |
|---|---|---|
| 1 | Abgleich und Commit | `origin/main` = `17d2e9e` (keine fremden Änderungen); Commit `9c72bfa` „Release v1.7.1: Code Quality & Financial Correctness“, Autor/Committer Robert Backhaus, keine AI-Attribution; Fast-Forward von `main`, Push `17d2e9e..9c72bfa` |
| 2 | Doku | README, CHANGELOG, ROADMAP, ARCHITECTURE, `docs/web.{de,en}.md`, `docs/trading-agent-architecture.en.md` auf v1.7.1 abgeglichen |
| 3 | Version und Tag | `viper_ai.__version__` 1.7.1; annotierter Tag `v1.7.1`, gepusht |
| 4 | Installer | `VIPER-AI-Setup-v1.7.1.exe` aus dem getaggten Stand, 33,6 MB, SHA256 `80982b56977372e7dc59f3e1bf7c5d96597b18d97c97d180ec19e43631d66480`; Import-Check OK, Version 1.7.1 |
| 5 | GitHub Release | https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.7.1 mit Installer und `SHA256SUMS.txt` |
| 6 | PROD-Update | `C:\tools\Viper-AI` über den Installer: erster stiller Lauf brach ab (siehe Befund), zweiter Lauf nach Beenden der Web-Prozesse erfolgreich; `viper-ai-install.json` 1.7.1, `viper_ai-1.7.1.dist-info`, Datensicherung `backup\update-1.7.1-*` |
| 7 | Funktionale PROD-Abnahme | Version 1.7.1 in Web und venv; Review und Monitoring für Gesamt, Depot 1 und Depot 2 im Web ohne Fehler; MCP-Profil `read` 22 Werkzeuge, `security_id` in beiden Review-Werkzeugen, Links auf Fall-IDs, Vertragswert `gegenrichtung`; Aufrufer `viper-ai-orchestrator` (Neubewertungsauslöser) läuft; Depotwert, Kostenbasis, Realisiertes, Dividenden und Performance je Bereich vor und nach dem Update identisch; `PRAGMA integrity_check` ok, keine Fremdschlüsselverletzung, Zeilenzahlen unverändert; sieben Aufgaben `Trading-*` Ready, Programmpfade vorhanden |

**Befund Installer (offen):** Die Prozessabfrage in `installer/viper-ai.iss` (`AppProcesses`) ist ungültiges WQL, weil der dritte
Teil `{app}` ohne `LikePattern` (nicht verdoppelte Backslashes) einsetzt. Der Installer erkennt dadurch laufende VIPER-Prozesse nicht und
beendet sie nicht. Beim Update mit laufender Weboberfläche war `runtime\python3.dll` gesperrt, das Setup brach ab, und der Rollback konnte das
bereits gelöschte `.venv` nicht wiederherstellen. Behoben durch Beenden der Web-Prozesse und erneuten Installer-Lauf. Bis zur Korrektur gilt:
VIPER vor einem Update beenden (Startmenü „VIPER-AI beenden“). Korrektur vorgemerkt für das nächste Release.

**Externer Befund:** Die Aufgabe `Trading-FXRates-Backfill` endete am 23.12. um 17:20 vor dem Update mit Ergebnis 1 (Zeitüberschreitung der Quelle
für NZD, übrige Währungen geschrieben); unabhängig von v1.7.1.
