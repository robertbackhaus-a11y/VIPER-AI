# VIPER-AI – Roadmap

**Stand:** 2026-12-27
**Ausgangspunkt:** VIPER-AI v1.10.0 (27.12.2026, Data Management & Universal Import)
**Erreicht:** VIPER-AI v1.10.0 (27.12.2026, Data Management & Universal Import); vorher v1.9.0 (27.12.2026, Risiko- und Stressszenarioanalyse), v1.8.0 (24.12.2026, Handbuch, Depotstrategie und manuelle Transaktionen), v1.7.2 (24.12.2026, Installer-Korrektur), v1.7.1 (23.12.2026, Code Quality & Financial Correctness) und v1.7.0 (23.12.2026).
**Ziel:** Eigenständige lokale Investment Decision Support Platform mit Weboberfläche und VIPER-spezifischer Reasoning-Orchestrierung; kein autonomer Trader.

Diese Roadmap ist die verbindliche Arbeitsgrundlage. Architektur und Begründungen: [ARCHITECTURE.md](ARCHITECTURE.md).
Status wird erst nach Prüfung auf „erledigt“ gesetzt. Mit v1.0.0 sind M0 bis M7 abgeschlossen, mit v1.4.3 auch M3b. Zuletzt abgeschlossen:
[v1.10.0 – Data Management & Universal Import](#v1100--data-management--universal-import); ein nächster Meilenstein ist noch nicht festgelegt, offene Punkte stehen unter [Nach v1.0.0](#nach-v100).

## Status

| Etappe | Status | Ergebnis |
|---|---|---|
| M0 Bestand und Architekturgrenzen | erledigt | Bestandsübersicht, Modulgrenzen, Migrationsliste (unten) |
| M1 Dünne Web-API | erledigt | `web/` (FastAPI, `viper-ai-web`), Engine-Modul `portfolio_history.py` |
| M2 Portfolio-Dashboard | erledigt | Seiten Dashboard, Portfolio, Position, Transaktionen |
| M3 Qt-Funktionsparität | erledigt | alle Qt-Workflows im Browser (Liste unten); Qt bleibt bis M6 verfügbar |
| M4 Reasoning-Orchestrierung | erledigt | LangGraph-Workflow `viper_reasoning.py`, Speicherung `analysis_store.py` |
| M5 Intelligence-Cockpit | erledigt | Seite Intelligence mit Thesen, Analysen, Prozessen, Ereignissen und Analysedetail |
| M3a Integrierte Aufgabenverwaltung | verworfen (24.10.2026) | APScheduler wieder entfernt; ersetzt durch die Task-Verwaltung in VIPER mit OS-Backends (M7). Produktion seit 24.10.2026 ohne integrierten Scheduler |
| M3b Depotwert-Graph mit vollständiger Historie | erledigt (17.12.2026) | Zeiträume bis MAX, zeitgewichtete Rendite; historische Yahoo-, EZB- und ARIVA-Xetra-Daten in PROD ergänzt, beide Depots und Gesamt lückenlos bewertet |
| M3c ETF-Datentask: Aktualität und Zeitzone | erledigt | Ursachen: UTC-verankerte Windows-Trigger, Checkout-Instanz ohne private ETF-Dateien |
| M3d Windows-Tasks per CLI verwalten | überholt durch M7 | `viper-ai tasks` bleibt, `Manage-TradingTasks.ps1` ist entfernt |
| M6 Web-Cutover und Qt-Ablösung | erledigt | Web ist einzige Oberfläche, Qt und `gui/` vollständig entfernt (24.10.2026); Produktion seit 24.10.2026 auf der Web-Version |
| Architektur-Bereinigung | erledigt | ein Runtime-Root aus `runtime_paths.py`, Host/Origin-Prüfung für schreibende Web-Aufrufe |
| M7 Task-Wahrheit in VIPER, Windows und Linux | erledigt, produktiv seit 24.10.2026 | `viper_ai/tasks`: Definitionen in VIPER, Backends Windows-Aufgabenplanung und systemd-Benutzer-Timer; CLI und Web gegen dieselbe Verwaltung |
| **v1.0.0** | **erreicht (24.10.2026)** | erster stabiler Release: Web-only, kein Qt, kein APScheduler, Task-Wahrheit in VIPER, Windows und Linux |
| **v1.1.0** | **erreicht (02.12.2026)** | mehrere Depots (Cash, Strategien, Swing-Kampagnen je Depot), Bewertungskennzahlen aus eigenen Daten mit automatischer Datenpflege, EUR-FX-Triangulation |
| **v1.2.0** | **erreicht (11.12.2026)** | Stammdatenpflege: Seite Stammdaten, geprüfter Yahoo-Symbolwechsel, Split-Neuabruf, SEC-CIK-Prüfung, Änderungsprotokoll `security_master_change` |
| **v1.2.1** | **erreicht (11.12.2026)** | Security Release: pypdf 6.21.4, geprüfte GitHub-Actions-Updates; keine Migration |
| **v1.2.2** | **erreicht (11.12.2026)** | Security Release: keine internen Details in Fehlerantworten, Sicherheits-Mindestversionen transitiver Pakete (meteorjson statt orjson); keine Migration |
| **v1.3.0** | **erreicht (16.12.2026)** | Investment Research: historische Fundamentals, nachvollziehbare Datenlage und begrenzte deterministische Trendbefunde; keine universelle Bewertungsformel oder automatische Orderausführung |
| **v1.3.1** | **erreicht (16.12.2026)** | Warm-Paper-GUI-Modernisierung nach REAPER-AI v1.6.1: rein visuell, HTML/CSS/Vanilla JavaScript, keine Engine-, API- oder Datenbankänderung |
| **v1.4.0** | **erreicht (16.12.2026)** | Investment Decision Support: getrennte Unternehmensqualität, Bewertung, Portfolio-Eignung und bestehende Engine-Aktion; kein Gesamtscore und keine automatische Rangfolge |
| **v1.4.1** | **erreicht (17.12.2026)** | Portfolio Capital Allocation Fix: Käufe des Aktionsplans gemeinsam innerhalb von Cash, Reserve und Swing-Maximum; keine neue Engine, keine Datenbankänderung |
| **v1.4.2** | **erreicht (17.12.2026)** | Deployment- und Portfolio-Scoping-Fix: Deploy-Manifest enthält Portfolio-Scoping- und Portfolio-/Cash-Migrationen, PROD entspricht dem Release-Stand; keine Engine- oder Datenbankänderung |
| **v1.4.3** | **erreicht (17.12.2026)** | Historical Portfolio Data Completion: Backfill berücksichtigt den letzten Schlusskurs vor einer ersten Transaktion an einem Nichthandelstag, M3b abgeschlossen; keine Änderung der Performanceberechnung, keine Datenbankänderung |
| **v1.5.0** | **erreicht (19.12.2026)** | Portfolio Construction: Zusammensetzung, Was-wäre-wenn und Variantenvergleich auf der bestehenden Planungslogik, durchgängiges Depot-Scoping; Abschluss mit Windows-Installer `VIPER-AI-Setup-v1.5.0.exe` ([Abschnitt](#v150--portfolio-construction)) |
| **v1.5.1** | **erreicht (19.12.2026)** | Candidate-Discovery-Fix: der History-Fetcher verwendet `WATCHLIST_HISTORY_RANGE`; Regressionstest; keine Engine-, Datenbank- oder Scheduleränderung |
| **v1.6.0** | **erreicht (22.12.2026)** | Investment Monitoring: was hat sich seit der letzten Investmententscheidung verändert ([Abschnitt](#v160--investment-monitoring)) |
| **v1.7.0** | **erreicht (23.12.2026)** | Investment Review: wie gut waren die bisherigen Investmententscheidungen ([Abschnitt](#v170--investment-review)) |
| **v1.7.2** | **erreicht (24.12.2026)** | Installer-Korrektur: Prozessprüfung, gesperrte Dateien, Wiederherstellung bei abgebrochenem Update ([Abschnitt](#v172--installer-korrektur)) |
| **v1.7.1** | **erreicht (23.12.2026)** | Code Quality & Financial Correctness: Befunde F-01–F-20 des Audits v1.6.0/v1.7.0 ([Abschnitt](#v171--code-quality--financial-correctness)) |
| **v1.8.0** | **erreicht (24.12.2026)** | Handbuch DE/EN in der Weboberfläche, Investmentstrategie je Depot, manuelle Transaktionsverwaltung ([Abschnitt](#v180--handbuch-depotstrategie-und-manuelle-transaktionen)) |
| **v1.9.0** | **erreicht (27.12.2026)** | Risiko- und Stressszenarioanalyse: Risikoprofil, Risikobeiträge, konfigurierbare Szenarien, historische Stressphasen, Cockpit ([Abschnitt](#v190--risiko--und-stressszenarioanalyse)) |
| **v1.10.0** | **erreicht (27.12.2026)** | Data Management & Universal Import: Kapital-Seite, Anfangsbestand, Mehrfacherfassung, universeller CSV-Import, Broker-Abgleich ([Abschnitt](#v1100--data-management--universal-import)) |
| Fundamental-Score | umgesetzt, noch nicht released | getrennter Fundamental-Score neben dem unveränderten Momentum-Score, Widerspruchshinweise; bewusste Ausnahme von „keine neuen Scores“, kein Gesamtscore ([Abschnitt](#fundamental-score--bewusste-ausnahme)) |

## Leitlinien

- VIPER ist eine Investment Decision Support Platform, kein autonomer Trader: keine automatische Orderausführung, keine künstlichen
  Gesamtscores, keine zweite Bewertungsengine. Deterministische Befunde und LLM-Interpretation bleiben getrennt. Einzige, bewusste Ausnahme von
  „keine neuen Scores“ ist der getrennte [Fundamental-Score](#fundamental-score--bewusste-ausnahme); ein Gesamtscore bleibt ausgeschlossen.
- VIPER bleibt eigenständig; keine Laufzeitabhängigkeit von REAPER-AI. REAPER-AI dient nur als technische Referenz (Warm Paper, Installer).
- Bestehende Trading-Engine, SQLite-Daten und bewährte Scheduler-Funktionen wiederverwenden.
- Parqet dient als Referenz für Portfolioübersichten, nicht als Vorlage für einen vollständigen Nachbau.
- Reasoning und Prozessarchitektur werden für Trading entwickelt, nicht aus REAPER übernommen.
- Schlanke lokale Single-User-Architektur; keine unnötigen Frameworks oder Enterprise-Strukturen.
- Dokumentation zusammen mit jeder funktionalen Änderung aktualisieren; wenige sinnvolle Tests statt großer Testsuiten.
- Qwen4 ist eine bevorzugte lokale Betriebsmodell-Konfiguration, kein Architektur- oder Release-Meilenstein; VIPER bleibt modell- und providerneutral.

## Geplante funktionale Folge

Die Release-Reihenfolge richtet sich nach den fachlichen Abhängigkeiten. v1.3.0 bis v1.4.3 haben die Datenbasis (Fundamentals, Bewertung,
vollständige Depothistorie), die getrennten Entscheidungsperspektiven und die gemeinsame Kapitalplanung geschaffen. Darauf baut auf:

1. **v1.5.0 Portfolio Construction:** Wie ist das Depot zusammengesetzt, und wie verändert eine geplante Umschichtung Konzentration, Sektoren,
   Korrelation, ETF-Überschneidung, Cash und Strategie-Allokation? Abschluss: Windows-Installer.
2. **v1.6.0 Investment Monitoring:** laufende Überwachung der Positionen und Thesen gegen die in v1.5.0 sichtbar gemachten Grenzen.
3. **v1.7.0 Investment Review:** rückblickende Auswertung von Entscheidungen, Thesen und tatsächlichen Transaktionen.

Kein Release führt eine neue Bewertungsengine, einen Gesamtscore oder eine automatische Orderausführung ein.

## v1.5.0 – Portfolio Construction

**Ziel:** Die Zusammensetzung eines Depots (oder des Gesamtportfolios) nachvollziehbar analysieren und geplante Veränderungen vor einer
Entscheidung durchspielen: Unternehmensqualität, Bewertung, verfügbares Cash, bestehende Positionen, Konzentration, Sektoren, Korrelation und
ETF-Überschneidungen. Ergebnis sind getrennte, belegte Befunde je Perspektive, keine Rangfolge, kein Gesamtscore, keine Order.

### Bestandsaufnahme (19.12.2026, Stand v1.4.3)

Vorhanden und wiederzuverwenden (keine Neuimplementierung):

| Fachfunktion | Modul (`tools/trading/`) | Stand und Grenze für Portfolio Construction |
|---|---|---|
| Depotwert, Positionen, Gewichte, Strategie-Allokation | `analysis_engine.build_portfolio_context`, `portfolio_context.py` | vollständig; Long-Term/Swing gegen `PortfolioTargetConfig` (60–70 % / 30–40 %), `project_strategy_capital_use` projiziert einen Betrag auf die Strategiegewichte |
| Kapitalzustand, Cash, Reserve, externe Finanzierung | `capital_state.py`, `SizingPolicyConfig` | vollständig, je Depot und gesamt |
| Gemeinsame Kapitalplanung (SELL/TRIM → ADD → BUY) | `portfolio_action_planner.py`, `entry_sizing.py`, `add_sizing.py` | vollständig, aber nur für Signale der Engine; ein vom Nutzer gewählter Betrag oder Verkauf ist nicht vorgesehen |
| Sektor- und Korrelationsgrenze | `portfolio_risk.py` (`RiskBook.assess`, `return_correlation`) | nur als Guard je Kauf im Planer; keine Sicht auf die Korrelation der gehaltenen Positionen untereinander |
| Einzelwertrisiko inkl. ETF-Anteilen | `effective_exposure.py`, `single_name_exposure.py` | vollständig; zählt Firmen mit direktem und ETF-Anteil, aber keine Überschneidung zwischen zwei ETFs |
| Sektoren mit ETF-Durchschau | `sector_overview.py`, `etf_lookthrough.py`, `etf_holdings.py` | vollständig für den Ist-Zustand; keine Projektion einer Veränderung |
| Unternehmensqualität und Bewertung | `analysis_engine.build_analysis_snapshot`, `valuation_metrics.py` | vollständig je Wertpapier |
| Getrennte Entscheidungsperspektiven | `investment_decision_support.py` (Seite Entscheidungsunterstützung) | bis fünf Wertpapiere; `sector_correlation_projection` bewusst `NOT_ASSESSED`, weil kein Betrag vorgegeben wird |
| Depot-Scoping | `portfolio_scope.py` (TEMP-Views je Verbindung), Web-Header `X-Viper-Portfolio` | Web durchgängig; MCP: `evaluate_watchlist_candidates`, `suggest_strategy_assignments` und `evaluate_swing_candidates` haben kein `portfolio_id` und rechnen immer gesamt |
| Intelligence | `viper_reasoning.py`, `analysis_store.py` | Fälle tragen Engine-Kontext und die drei Perspektiven, aber keinen Zusammensetzungskontext des Depots |

Tatsächlich fehlend:

1. Eine zusammenhängende Sicht auf die **Zusammensetzung** eines Depots: Konzentration (größte Positionen und Firmen nach effektivem Anteil),
   Korrelationscluster der gehaltenen Positionen, paarweise **ETF-Überschneidung**, Cash-Anteil, Strategie-Allokation gegen Zielbänder sowie
   Qualitäts- und Bewertungslage je Position, mit ausgewiesenen Datenlücken.
2. **Was-wäre-wenn**: die Wirkung einer vom Nutzer angegebenen Veränderung (Kauf mit Betrag, Verkauf/Teilverkauf, Cash-Änderung) auf diese Kennzahlen
   und auf die bestehenden Grenzen (Cash-Reserve, Swing-Maximum, Einzelwert-, Sektor- und Korrelationsgrenze).
3. **Variantenvergleich**: zwei bis drei solcher Veränderungen nebeneinander gegen den Ist-Zustand, ohne Rangfolge.
4. Depot-Scoping der drei genannten MCP-Werkzeuge.
5. Integration in Web, Chat (READ-Werkzeug) und Intelligence.
6. Windows-Installer.

### Abgrenzung

- Keine neue Bewertungsengine, kein Gesamtscore, keine automatische Rangfolge, keine Optimierung (kein Mean-Variance, keine Zielgewichte aus einem
  Algorithmus), keine automatische Orderausführung, keine Buchung aus einem Szenario.
- Szenarien sind Rechnungen im Speicher; sie werden nicht in der Datenbank gespeichert (Bedarf erst mit v1.6.0/v1.7.0 prüfen).
- Keine neue Tabelle und keine Migration, solange kein nachgewiesener Bedarf besteht.
- Grenzen und Zielbänder bleiben die vorhandenen aus `strategy_config.py`; v1.5.0 macht sie sichtbar, ändert sie nicht.

### Arbeitspakete (sequenziell)

Reihenfolge nach Freigabe vom 19.12.2026: P4, P1, P2, P3, P5, P6, P7, P8.

**P4 – Durchgängiges Depot-Scoping.** `portfolio_id` für `evaluate_watchlist_candidates`, `suggest_strategy_assignments` und `evaluate_swing_candidates`
(gleiche Konvention wie die übrigen Werkzeuge); P1–P3 von Anfang an über `portfolio_scope.scope`. Gezielte Prüfung, dass Einzeldepot und `Gesamt`
konsistent sind (Summe der Depots = Gesamt bei Wert und Cash).
*Ergebnis (19.12.2026):* `evaluate_watchlist_candidates`, `suggest_strategy_assignments` und `evaluate_swing_candidates` nehmen `portfolio_id`
(Web setzt es aus dem Depotwähler). Geprüft auf der Produktionsdatenbank (nur lesend): Summe der Depots = Gesamt bei Marktwert und Cash; alle drei
Werkzeuge antworten je Depot und gesamt.

**P1 – Zusammensetzungsanalyse (Engine, rein lesend).** Neues schlankes Modul `portfolio_construction.py`, das nur bestehende Bausteine zusammensetzt:
`build_portfolio_context`, `capital_state`, `effective_exposure`, `sector_overview`, `portfolio_risk.return_correlation` (Paare der gehaltenen
Positionen, gleiche Schwelle und Mindesthistorie wie der Guard) und `build_analysis_snapshot` je Position. Neu berechnet werden nur Kennzahlen, die es
nirgends gibt: Anteil der größten 1/5/10 Positionen und Firmen, Korrelationscluster der Bestände, paarweise ETF-Überschneidung aus den gespeicherten
ETF-Holdings (Summe der kleineren Gewichte gemeinsamer Firmen, gleiche Firmenzuordnung wie `effective_exposure`). Jede Kennzahl mit Datenstand und
Grund, wenn sie nicht berechenbar ist.
*Abnahme:* Werte stimmen mit Dashboard, Sektorseite und Einzelwertrisiko überein (Produktionsdatenbank, nur lesend), je Depot und gesamt.
*Ergebnis (19.12.2026):* `tools/trading/portfolio_construction.py`, `build_composition`; `sector_overview.build_sector_overview` nimmt dafür optional einen
vorhandenen Portfoliokontext. Geprüft (Produktionsdatenbank und private ETF-Dateien, nur lesend, je Depot und gesamt): Marktwert = Portfoliokontext,
Sektorgewichte = Sektorseite, größte Firma = Einzelwertrisiko, beide Abgleichsprüfungen der Quellmodule ok.

**P2 – Was-wäre-wenn.** Eine Veränderungsliste (Kauf mit EUR-Betrag oder Stückzahl, Verkauf/Teilverkauf, Cash-Ein-/Auszahlung) wird auf eine Kopie des
Portfoliokontexts angewendet; danach dieselbe Analyse wie P1 plus die Prüfungen der bestehenden Regeln: `entry_sizing`/`add_sizing`-Grenzen
(Einzelwert, Swing-Maximum, Ganzzahligkeit), Cash-Reserve, `RiskBook.assess` (Sektor, Korrelation) und `project_strategy_capital_use`. Verkäufe mit der
Steuerschätzung des Planers. Verstöße werden als Befund mit Grenze und Wert gezeigt, nicht verhindert.
*Abnahme:* Ein Kauf, den der Planer aus Kapitalgründen ablehnt, zeigt im Szenario denselben Grund; Ist-Zustand bleibt unverändert.
*Ergebnis (19.12.2026):* `apply_changes` / `build_scenario`; je Kauf zusätzlich die Kapitalregeln des Planers mit seinen Codes
(`ENTRY_CASH_RESERVE_LIMIT`, `ENTRY_SECURITY_WEIGHT_LIMIT`, `ENTRY_SWING_ALLOCATION_LIMIT`, `ENTRY_INITIAL_WEIGHT_LIMIT`). Geprüft: Die SELL/TRIM- und
ADD/BUY-Mengen eines Planerlaufs als Szenario ergeben denselben Cash-Endstand wie der Planer; der erste Kauf, den der Planer mit
`STOPPED_CAPITAL_EXHAUSTED` stoppt, zeigt im Szenario `ENTRY_CASH_RESERVE_LIMIT`. Der Ist-Zustand bleibt unverändert.

**P3 – Variantenvergleich.** Bis drei Szenarien aus P2 nebeneinander gegen den Ist-Zustand: je Kennzahl Wert und Differenz, je Grenze eingehalten oder
verletzt. Keine Sortierung nach „besser“.
*Abnahme:* Zwei Varianten mit unterschiedlichem Sektorschwerpunkt zeigen nachvollziehbar unterschiedliche Sektor- und Korrelationsbefunde.
*Ergebnis (19.12.2026):* `build_portfolio_construction` (Ist-Zustand plus bis drei Varianten in der gegebenen Reihenfolge, Kennzahlen mit Differenz,
Sektorverschiebung, neue und entfallene Befunde). Geprüft mit einer Halbleiter- und einer defensiven Variante: gegenläufige Sektor- und Clusterwirkung.

**P5 – Web und Intelligence.** Neue Seite „Portfolio-Konstruktion“ (Zusammensetzung, Szenario-Editor, Vergleich) im bestehenden Warm-Paper-Stil, ohne
Framework; Einstieg aus Planner und Entscheidungsunterstützung (dort ersetzt die Szenario-Projektion das bisherige `NOT_ASSESSED`, wenn der Nutzer einen
Betrag angibt). MCP: ein READ-Werkzeug `get_portfolio_construction` (Ist-Zustand und optional Szenarien) für Chat und Intelligence. Intelligence-Fälle
erhalten den Zusammensetzungskontext des Wertpapiers (Anteil, Sektor, Cluster, ETF-Überschneidung) als weitere getrennte Perspektive.
*Abnahme:* Ein kompletter Ablauf im Browser mit echten Daten: Zusammensetzung lesen, zwei Varianten anlegen, vergleichen; ein Intelligence-Fall zeigt den
Kontext.
*Ergebnis (19.12.2026):* Seite `web/static/js/construction.js` (Route `#/construction`, `#/construction/buy-<id>` mit vorbelegtem Kauf), Links aus
Entscheidungsunterstützung („Kauf als Szenario prüfen“) und Planner; READ-Tool `get_portfolio_construction` (`detail=false` für Chat und Vergleich,
unter 40.000 Zeichen); Intelligence: Abschnitt `construction` im Risiko-Kontext, Belege `portfolio:cluster` / `portfolio:company`, Anzeige auf der
Analyseseite. Die Szenario-Projektion bleibt auf der eigenen Seite; die Entscheidungsunterstützung verlinkt dorthin, statt `NOT_ASSESSED` selbst zu
ersetzen. Geprüft im Browser auf einer Kopie der Produktionsdatenbank (Zusammensetzung, Variante mit Kauf, Vergleich, Vorbelegung aus dem Link) und mit
einem vollständigen Intelligence-Fall, dessen Begründung die Depotzusammensetzung getrennt nennt.

**P6 – Erforderliche Abhängigkeitsänderungen.** Nur was v1.5.0 tatsächlich braucht: Sicherheitsbefunde der gepinnten Pakete zum Zeitpunkt des
Installer-Builds und Änderungen, ohne die der Installer-Build (eigene Python-Umgebung, `pip check`) nicht sauber ist. Keine pauschale
Paketmodernisierung; die vorgemerkten Updates unter [Technische Wartung](#technische-wartung-für-v150) bleiben offen, solange kein solcher Bedarf besteht.
Vor dem Installer, weil der Installer die Abhängigkeiten festschreibt.
*Ergebnis (19.12.2026):* Keine Änderung nötig. Die installierten Versionen (64 Pakete) ohne offenen Befund in der OSV-Datenbank; die Installer-Umgebung
löst mit den bestehenden Pins auf, `uv pip check` ist Teil des Builds. Die vorgemerkten Updates bleiben offen.

**P7 – Windows-Installer (abschließendes Arbeitspaket vor dem Release).** Details unten.

**P8 – Release v1.5.0.** README, ARCHITECTURE.md, `docs/web.*.md`, CHANGELOG; Installer-Kandidat prüfen, Freigabe, Veröffentlichung. Produktionsumstellung
nur nach separater Freigabe.

### P7 – Windows-Installer

Referenz ist das Inno-Setup-Verfahren von REAPER-AI v2.0.0 (`installer/reaper-ai.iss`, `installer/build-installer.ps1`,
`.github/workflows/release-installer.yml`, `docs/RELEASE-PROCESS.md`); übernommen wird das Verfahren, nicht der Code als Laufzeitabhängigkeit.

**Übernommen:** Inno Setup 6, Benutzerinstallation ohne Adminrechte (`PrivilegesRequired=lowest`), eigene CPython-3.12-Laufzeit (`runtime\`) mit `.venv`
aus dem gebauten Wheel (uv), `pyvenv.cfg` wird bei der Installation für das gewählte Verzeichnis geschrieben, Programmdateien (`runtime\`, `.venv\`) werden
bei jedem Update vollständig ersetzt, Daten nie; laufende Instanz erkennen und beenden, sonst Abbruch mit Hinweis; Datensicherung vor dem Update;
Deinstallation entfernt nur Programmdateien; Build-Skript mit `SHA256SUMS.txt`; Release-Kandidat per `workflow_dispatch` als Entwurf, Veröffentlichung nach
Freigabe; Lizenz- und Drittanbieterhinweise im Setup.

**Bewusst abweichend von REAPER:**
- Kein Cython-/Native-Wheel und kein getrenntes Distributions-Repository: VIPER ist Apache-2.0 und öffentlich; normales Wheel, Release im VIPER-Repository.
- Kein eigener C-Launcher: die vorhandenen GUI-Skripte `viper-ai-start.exe` (Start ohne Konsole) reichen als Ziel der Verknüpfungen; damit entfällt MSVC
  als Build-Voraussetzung.
- GitHub-Actions auf Commit-SHAs gepinnt (Konvention seit v1.2.1).

**VIPER-spezifische Anforderungen:**
- Standardverzeichnis `C:\tools\Viper-AI`, im Setup frei wählbar (`UsePreviousAppDir`: ein Update erkennt das bisherige Verzeichnis).
- Alle Laufzeitpfade aus dem Installationsverzeichnis: Heute leitet `runtime_paths.trading_root()` den Root aus `VIPER_TRADING_ROOT` oder dem festen
  Standard ab. Neu: eine Installationsmarkierung im Installationsverzeichnis (neben `.venv`) macht dieses Verzeichnis zum Root, wenn keine
  Umgebungsvariable gesetzt ist. Datenbank, Logs, `scheduler\tasks.json`, `app\universe`, `app\data` und Sicherungen folgen daraus ohne weitere Änderung.
  Die Aufgabenplanung (`viper_ai/tasks`, `environment_problem`) und der MCP-Server lesen denselben Root.
- Bestehende Installation erkennen: Inno-Installation (AppId) oder bisherige pip-Installation (`<Verzeichnis>\.venv` mit `viper-ai`, `data\trading.db`).
  Beides wird regulär aktualisiert; die Umstellung der pip-Installation braucht keinen Neuaufbau der Datenbasis.
- Erhalten: `data\` (Datenbank mit `-wal`/`-shm`, Berichte, Caches), `app\universe\*_local.json`, `app\data`, `logs\`, `scheduler\`, `backup\` und die
  Einstellungen unter `%LOCALAPPDATA%\VIPER-AI`. Ein in den Einstellungen gespeicherter Datenbankpfad außerhalb des Roots wird gemeldet, nicht geändert.
- Sicherung vor dem Update: Datenbank (konsistent, bei beendetem VIPER), private Dateien und `scheduler\tasks.json` nach `backup\update-<Version>-<Zeit>`.
- Laufende Instanz: Erkennung über `http://127.0.0.1:8765/`; für das reguläre Beenden fehlt heute ein Stop-Befehl, neu minimal `viper-ai stop`. Ein laufender
  VIPER-Task (`viper-ai tasks status`) blockiert das Update mit Hinweis.
- Python-Umgebung, Starter und Verknüpfungen: Startmenü (Start, Beenden), optionale Desktop-Verknüpfung, optionaler Autostart
  (`viper-ai-start --no-browser` in `shell:startup`); vorhandene Verknüpfungen auf dieselben Ziele bleiben gültig.
- Aufgabenplanung: Die Windows-Tasks zeigen auf `<Verzeichnis>\.venv\Scripts\pythonw.exe`. Wenn VIPER-Tasks bereits deployt sind, führt das Setup nach der
  Installation `viper-ai tasks deploy` aus (idempotent, behält Zeitplan und Aktiviert-Zustand); ohne vorhandene Tasks wird nichts registriert.
- MCP-Clients, die `<Verzeichnis>\.venv\Scripts\viper-ai-mcp.exe` aufrufen, funktionieren nach dem Update unverändert.
- Keine automatische Datenbankmigration durch das Setup; ein Release mit Migration nennt sie wie bisher im CHANGELOG.
- Release-Artefakt `VIPER-AI-Setup-v1.5.0.exe` mit `SHA256SUMS.txt`. Die pip-Installation (auch Linux) bleibt unterstützt.
- `deploy/Deploy-TradingAgent.ps1` (klassischer Deploy nach `C:\tools\trading`) prüfen: wird er nicht mehr genutzt, mit dem Installer entfernen.

*Abnahme:* (1) Neuinstallation in ein frei gewähltes Verzeichnis: Start, Root = Installationsverzeichnis, Tasks-Probelauf zeigt dieses Verzeichnis.
(2) Update einer Inno-Installation. (3) Umstellung einer Kopie der bestehenden pip-Installation `C:\tools\Viper-AI`: Datenbank, private Dateien,
Einstellungen und Tasks unverändert nutzbar, `PRAGMA integrity_check` ok, Depotwerte identisch. (4) Deinstallation lässt Daten stehen.
Produktionsumstellung erst nach Freigabe.

*Ergebnis (19.12.2026):* `installer/viper-ai.iss`, `installer/build-installer.ps1`, `installer/third_party_notices.py`,
`.github/workflows/release-installer.yml`; Markierung `viper-ai-install.json` in `runtime_paths` (Reihenfolge `VIPER_TRADING_ROOT` > Installationsordner >
Standard), `viper-ai stop` mit `POST /api/shutdown`. Abweichend vom Plan: Die `.venv` wird mit `uv venv --relocatable` gebaut, damit die
Konsolenbefehle (`viper-ai.exe`, `viper-ai-start.exe`, `viper-ai-mcp.exe`) in jedem Ordner laufen; die laufende Instanz wird an den Prozessen der
Installation erkannt (nicht am Port), damit eine andere Installation auf 8765 nie beendet wird; eine Version ohne Stop-Endpunkt (1.4.3) wird über
ihre Web-Prozesse beendet. Ist die Benutzer-Umgebungsvariable `VIPER_TRADING_ROOT` auf einen anderen Ordner gesetzt, meldet das Setup das (sie hat Vorrang).
Geprüft (Setup 33 MB): (1) Neuinstallation in einen Ordner mit Leerzeichen: Start, Root = Installationsordner. (2)/(3) Übernahme einer
v1.4.3-pip-Installation mit Kopie der Produktionsdatenbank und der privaten Dateien: Datenbank bitgleich, Sicherung angelegt, Root, private Dateien und
`get_portfolio_construction` im neuen Web in Ordnung; Update über einen laufenden Server beendet ihn; `viper-ai stop` beendet ihn regulär; Tasks-Probelauf
aus der Installation. (4) Deinstallation lässt `data`, `app`, `logs`, `backup` stehen. Nicht geprüft: das echte `tasks deploy` (hätte die Produktions-Tasks
umgehängt). Alle VIPER-Installationen eines Benutzers teilen die Task-Namen; vorgesehen ist eine Installation je Benutzer.
`deploy/Deploy-TradingAgent.ps1` bleibt vorerst (von `runtime_paths` und der Architektur-Doku referenziert); der Installer ersetzt ihn als Standardweg.

### Prüfungsumfang v1.5.0

Wenige gezielte Prüfungen statt einer Testkampagne: P1 gegen bestehende Seiten (echte Daten, nur lesend), ein Szenario mit Planer-Abgleich (P2),
Depot-Konsistenz (P4), ein Browser-Durchlauf (P5), die vier Installer-Abnahmen (P7).

## v1.6.0 – Investment Monitoring

**Status:** abgeschlossen am 22.12.2026 (Release v1.6.0); Abnahme je Arbeitspaket unten.

**Ziel:** Beantworten, was sich seit der letzten Investmententscheidung verändert und Aufmerksamkeit erfordert – je Wertpapier, je Position und
für das Gesamtportfolio. Ergebnis sind getrennte, belegte Veränderungen mit Datum und Datenstand: keine zweite Engine, keine neuen Scores,
keine Gesamtbewertung, keine automatische Rangfolge, keine automatische Orderausführung.

**Leitlinien für dieses Release:** bestehende Funktionen wiederverwenden statt neu zu bauen; keine zweite Bewertungs-, Risiko-, Reasoning- oder
Scheduler-Engine; keine neuen Datenbanktabellen, Frameworks oder Abstraktionsschichten; keine Laufzeitabhängigkeit von REAPER-AI; Modell- und
Providerneutralität; deterministische Befunde und LLM-Interpretation getrennt; wenige gezielte Prüfungen.

### Bestandsaufnahme (Stand v1.5.1)

Vorhanden und wiederzuverwenden (keine Neuimplementierung):

| Frage | vorhandene Funktionen wiederverwenden | Status |
|---|---|---|
| Was hat sich seit dem letzten Analysestand je Wertpapier verändert? | `viper_reasoning.fingerprint`, `viper_reasoning.staleness`, `viper_reasoning.gather`, `analysis_store.list_cases` | Bausteine vorhanden; die Gegenüberstellung „heute gegen letzten abgeschlossenen Fall“ existiert nicht als Sicht |
| Fundamental- und Bewertungsveränderung | `valuation_metrics.calculate/latest/trailing/ttm_flows/shares_conflict/shares_jump/depositary_shares`, Tabellen `fundamentals`, `fundamentals_gap`, `valuation_metrics` | Daten und Kennzahlen vorhanden; kein Vorher/Nachher-Vergleich je Kennzahl |
| Exposure-, Gewichts- und Konzentrationsveränderung | `portfolio_construction.build_composition`, `build_portfolio_construction`, `portfolio_scope.scope`, `portfolio_context.project_strategy_capital_use`, `portfolio_risk.RiskBook.assess`/`return_correlation`, `effective_exposure`, `single_name_exposure`, `sector_overview`, `etf_lookthrough` | Ist-Zustand und Szenarien vorhanden; kein Vergleich gegen einen Referenzstand |
| Ereignisse und News zuordnen | `market_intelligence.news_events`, `data_freshness.events_news`, `opportunity_view.news_context`, `security_aliases`, `viper_reasoning._distinct_news`, `Backfill-TradingEventsNews.py` | Beschaffung und Zuordnung im Einzelfall vorhanden; keine wiederkehrende, deduplizierte Ereignissicht je Position/These |
| Neubewertung auslösen | `viper_reasoning.start_case/run_case/resume`, `analysis_store` (`analysis_case.trigger`, `supersedes_id`), `Run-TradingOrchestrator.py` | Pipeline und Neubewertung über `supersedes_id` vorhanden; kein dokumentierter, fachlicher Auslöser |
| Anzeige und Chat/MCP-Nutzung | `web/app.py` (`/api/views/*`, `/api/read/{tool}`), `web/pages.py`, `web/static/js/intelligence.js`, `dashboard.js`, `construction.js`, `mcp-tools/trading_sqlite.py`, `mcp-tools/tool_policy.py` | Muster vorhanden; keine Monitoring-Ansicht |
| Datenqualität, Aktualität, Vergleichbarkeit | `data_freshness`, `Audit-TradingDataQuality.py`, `Refresh-TradingValuationMetrics.py` | vorhanden, wird als Befund ergänzt, nicht ersetzt |

Tatsächlich fehlend: eine deterministische Vergleichsfunktion je Wertpapier (IM01/IM02), eine Vergleichssicht des Portfolios gegen einen Referenzstand
(IM03), eine deduplizierte Ereigniszuordnung (IM04), eine Auslöserregel für Neubewertungen (IM05) und die Monitoring-Ansicht samt MCP-Werkzeug
(IM06). Alles andere ist Wiederverwendung.

### Abgrenzung

- Keine neue Tabelle und keine Migration, solange kein nachgewiesener Bedarf besteht; keine neuen Scores, keine Gesamtbewertung, keine Rangfolge.
- Keine neue Nachrichtenoquelle und keine eigene Beschaffungsarchitektur; keine zweite Scheduler- oder Reasoning-Engine, keine Hintergrund-Schleife.
- Keine automatische Orderausführung und keine Buchung; Vergleichssichten bleiben Rechnungen im Speicher bzw. Ableitungen vorhandener Tabellen.
- Bestehende Grenzen und Zielbänder aus `strategy_config.py` bleiben unverändert; v1.6.0 macht Verstöße sichtbar, verhindert nichts.

### Arbeitspakete (sequenziell)

Reihenfolge: IM01, IM02, IM03, IM04, IM05, IM06, IM07, IM08. Jedes Arbeitspaket ist abgeschlossen; Ziel, Abnahme und Ergebnis stehen je Paket.

**IM01 – Thesen-Veränderungen nachvollziehbar.** Je Wertpapier der Vergleich zum letzten abgeschlossenen `analysis_case` (neu / unverändert /
fachlich relevant) mit `fingerprint`, `staleness`, `list_cases`; keine neue Tabelle, keine Scores, keine LLM-Aufrufe.
*Abnahme:* erledigt. *Ergebnis:* `tools/trading/thesis_monitor.py` (`changes`, `classify`) vergleicht je Wertpapier den letzten abgeschlossenen
`analysis_case` mit dem heutigen Stand; Nachweis `tests/test_thesis_monitor.py` im `unittest discover`-Lauf (34 Tests OK).

**IM02 – Fundamental- und Bewertungsbefund.** Vorher/Nachher je Kennzahl (Umsatz, Ergebnis, Marge, Cashflow, Verschuldung, Aktienanzahl,
vorhandene Bewertungskennzahlen) auf Basis `valuation_metrics`; Vergleichbarkeit nur bei gleichem Währungs-/Periodenbezug, mit
Veröffentlichungszeitpunkt und Datenqualität.
*Abnahme:* erledigt. *Ergebnis:* `tools/trading/fundamental_monitor.py` liefert Vorher/Nachher je Kennzahl plus Basis-Hinweis, wann die beiden
Stände nicht auf derselben Währungs-/Periodenbasis stehen; keine neue Bewertungsengine, kein Gesamtscore. Nachweis `tests/test_fundamental_monitor.py`.

**IM03 – Portfolio-Exposure-Veränderungen.** Vergleich aktuell gegen Referenzstand (Gewichte, Konzentration, Sektoren, effektivste Firma,
Korrelationscluster, Cash/Reserve/Strategie-Allokation) über `portfolio_construction`, `portfolio_scope`, `portfolio_risk`,
`effective_exposure`, `sector_overview`, `etf_lookthrough`; durchgängig je Einzeldepot und gesamt.
*Abnahme:* erledigt. *Ergebnis:* `tools/trading/portfolio_monitor.py` vergleicht gegen einen Referenzstand (`holdings_at`, `reference_as_of`)
über die vorhandene `portfolio_scope`; Nachweis `tests/test_portfolio_monitor.py` (inkl. Scope-Test `test_portfolio_scope_limits_held_positions`).

**IM04 – Ereigniszuordnung ohne Doppelmeldungen.** Vorhandene News/Events (`market_intelligence.news_events`, `data_freshness.events_news`,
`opportunity_view.news_context`, `security_aliases`) den Positionen, Watchlist-Kandidaten und Thesen zuordnen; Deduplizierung über
`viper_reasoning._distinct_news`. Keine neuen Quellen, keine neuen Tabellen.
*Abnahme:* erledigt. *Ergebnis:* `tools/trading/event_monitor.py` ordnet vorhandene News/Events Positionen, Watchlist-Kandidaten und Thesen zu
(Fenster der letzten 90 Tage, Deduplizierung über `AliasIndex`); keine neue Nachrichtenoquelle. Nachweis `tests/test_event_monitor.py`.

**IM05 – Gezielte Neubewertung mit Auslöser.** Fachlich relevante Veränderungen aus IM01–IM04 kennzeichnen und den Auslöser anzeigen
(Ereignis, Vorher-Wert, Nachher-Wert, Schwelle aus `strategy_config`); reine tägliche Kursaktualisierung löst keinen Lauf aus. Aufruf nur auf
Nutzerwunsch oder im bestehend
[... 402 characters omitted ...]

das Monitoring-Cockpit (`monitoring_cockpit.py`) über `get_monitoring_cockpit`.
*Abnahme:* erledigt. *Ergebnis:* `tools/trading/monitoring_cockpit.py` (`cockpit`) liefert die sieben Blöcke theses/changes/fundamentals/
exposure/events/revaluations/links; Web-Ansicht `web/static/js/monitoring.js` mit Endpoint `/api/views/monitoring`, MCP-`read`-Profil jetzt
20 Werkzeuge. Nachweis: Browser-Durchlauf der Ansicht (Screenshot `docs/images/web-monitoring.png`) und `mcp_cockpit_check`-Lauf aus IM06.

**IM06 – Monitoring-Cockpit und MCP.** Monitoring-Ansicht im bestehenden Warm-Paper-Design (Thesen, relevante Veränderungen, Fundamental-/
Bewertungsbefund, Exposure-Veränderung, Ereignisse, offene Neubewertungen, Verlinkung in die Intelligence-Analyse) und ein READ-Werkzeug
für Chat/MCP; ruft die Vergleichsfunktionen aus IM01–IM05 auf, dupliziert nichts.
*Abnahme:* erledigt am 23.12.2026. *Ergebnis:* siehe Abschnitt IM06 oben; die Ansicht ist im bestehenden Warm-Paper-Design umgesetzt, der
Screenshot `docs\images\web-monitoring.png` zeigt bewusst fiktive Demodaten (keine Produktions- oder Depotdaten im Repository).

**IM07 – Operative Restpunkte prüfen.** Sechs bekannte Punkte gezielt prüfen und nur bei nachgewiesenem Bedarf korrigieren: TSM-IR-Parser,
ETF-Refresh-Befund `NOT_THE_FUND`, Yahoo-Quellenbefund `ROG.SW`, fehlende SEK-Unterstützung bei Candidate Discovery, unspezifische
Installer-Prozesserkennung (`.venv`), irreführende Meldung „no symbol delivered market data“.
*Abnahme:* offen. *Ergebnis:* geprüft am 19.12.2026 gegen die Produktionsdatenbank `C:\tools\Viper-AI\data\trading.db`
(nur lesend) und eine Datenbankkopie in `C:\tools\Reaper-AI\data\tmp\im07`; `python -m unittest discover` → 34 Tests OK.

| Punkt | Befund | Entscheidung |
|---|---|---|
| TSM-IR-Parser | `Backfill-TradingFundamentalsIR.py::main` fing je Firma Exceptions ab, setzte `status='failed'` und gab unabhängig davon immer 0 zurück; der TSM-Parser selbst liefert für 2025/2026 korrekte Quartalsreihen (IR-Lauf: 19 Wertpapiere, 138 Zeilen). | **korrigiert:** Exit-Code ist jetzt 1, wenn mindestens ein Wertpapier `failed` ist. Nachgewiesen: werfender Parser in `PARSERS` → `SystemExit` 1, vorher immer 0. |
| ETF-Refresh `NOT_THE_FUND` | `etf_refresh.py` meldet `NOT_THE_FUND` bewusst als Validierungsguard (Zeilen 285, 310, 408, 433, 675), wenn die geladene Datei kein Fonds-/ETF-Format ist. | **kein Handlungsbedarf, Befund bleibt** – korrektes Daten-/Providerverhalten, keine Codeänderung. |
| Yahoo-Quellenbefund `ROG.SW` | Production DB enthält keine `ROG%`-Zeile, kein Code referenziert `ROG.SW`; der Befund betrifft eine externe Yahoo-Quelle, keinen Codepfad. | **kein Handlungsbedarf, Befund bleibt** – keine Codeänderung. |
| Fehlende SEK-Unterstützung | `fx_rates` enthielt nur EUR→AUD, CAD, CHF, CNY, DKK, GBP, JPY, KRW, NZD, USD; `Backfill-TradingFXRatesECB.py::DEFAULT_QUOTE_CURRENCIES` ließ SEK weg, obwohl das Universum `SAAB-B.ST` (SEK) führt → Discovery meldete `UNSUPPORTED_CURRENCY`. | **korrigiert:** SEK ist jetzt Standard-Quote-Währung. Nachgewiesen: mit ECB→SEK-Kurs in der DB-Kopie erreicht `SAAB-B.ST` `DISCOVERY_READY` (Exit 0), ohne Kurs `UNSUPPORTED_CURRENCY`. |
| Installer-Prozesserkennung | `installer/viper-ai.iss:145` matchte `CommandLine LIKE '%<app>\.venv\%'`; jede Kommandozeile, die diesen Pfad nur nennt (Editor-Task, Build-Skript, Shell), wurde als VIPER-Prozess gewertet und beendet. | **korrigiert:** WMI-Query verlangt zusätzlich einen VIPER-Bezug (`viper_ai`/`viper-ai`/Installationspfad) in der Kommandozeile. ISCC kompiliert das Skript bis in die [Files]-Sektion (Abbruch nur noch fehlendes Staging-Verzeichnis). |
| Fehlermeldung Candidate Discovery | `Discover-TradingCandidates.py:145` prüfte nur „kein Kandidat mit `NO_MARKET_DATA`“ und meldete pauschal ein Netzwerk-/Providerproblem – auch wenn Kandidaten aus anderen Gründen fehlen oder das Universum leer ist. | **korrigiert:** Meldung nennt die tatsächlich beobachteten Reason-Codes mit Anzahl und erklärt die Bedeutung (inkl. Hinweis auf den FX-Backfill bei `UNSUPPORTED_CURRENCY`); Exit-Code 2 bleibt. Nachgewiesen: Lauf gegen die DB-Kopie meldet `ALREADY_IN_PORTFOLIO (1), UNSUPPORTED_CURRENCY (1)` statt der pauschalen Netzwerkmeldung. |

**IM08 – Release v1.6.0.** README, CHANGELOG, ROADMAP, betroffene Dokumentation, Screenshots der betroffenen Ansichten, Windows-Installer nach
dem bestehenden Verfahren, `pyproject.toml` auf 1.6.0. Kein Commit/Push/Tag ohne ausdrückliche Freigabe.
*Abnahme:* erledigt am 22.12.2026. *Ergebnis:* `installer\build-installer.ps1` lieferte `dist\installer\VIPER-AI-Setup-v1.6.0.exe`
(35 123 798 Bytes); stille Installation nach `C:\tools\Reaper-AI\data\tmp\im08\app` → `viper-ai --version` meldet `VIPER-AI 1.6.0`;
`python -m unittest discover` → 34 Tests OK; README/CHANGELOG/ROADMAP/ARCHITECTURE aktualisiert, Screenshots in `docs\images` erneuert.
Commit, Push, annotierter Tag `v1.6.0` und GitHub-Release wurden am 23.12.2026 nach ausdrücklicher Freigabe ausgeführt.

### Offene Optimierungspunkte nach v1.6.0

- **Ladezeit des Monitoring-Endpunkts `/api/views/monitoring`.** Der Endpunkt composet sieben Blöcke aus `monitoring_cockpit.py` und damit
  mehrere SQL-Abfragen über die Produktionsdatenbank je Aufruf; der Aufruf ist nicht gecacht. Beobachtet wurde eine spürbare Verzögerung beim
  ersten Öffnen der Monitoring-Ansicht. **offen** – Kandidaten für eine spätere Etappe: Blockweises Nachladen im Frontend, ein kurzer
  Prozess-/Ergebnis-Cache für die Vergleichsblöcke oder eine gebündelte Abfrage. Keine Umsetzung in v1.6.0 (Scope des Releases).

### Prüfungsumfang v1.6.0

Wenige gezielte Prüfungen: deterministische Vergleichsfunktionen gegen eine Kopie der Produktionsdatenbank (nur lesend), ein Browser-Durchlauf
durch die Monitoring-Ansicht, ein dokumentierter Neubewertungsauslöser, die sechs operativen Restpunkte aus IM07 je mit Befund.

## v1.7.0 – Investment Review

**Status:** abgeschlossen am 23.12.2026 (Release v1.7.0); Abnahme je Arbeitspaket unten.

**Ziel:** Beantworten, wie gut die bisherigen Investmententscheidungen waren und welche Erkenntnisse sich daraus für zukünftige Entscheidungen
ergeben – je Wertpapier, je Einzeldepot und für das Gesamtportfolio. Ergebnis sind nachvollziehbare Entscheidungsabläufe, die Gegenüberstellung von
Empfehlung und tatsächlicher Entscheidung sowie die Trennung von Entscheidungsqualität und späterem finanziellen Ergebnis. Keine zweite Engine,
keine künstlichen Qualitätsscores, keine Gesamtbewertung, keine automatische Orderausführung.

**Leitlinien für dieses Release:** vorhandene Berechnungen wiederverwenden statt neu zu bauen; keine zweite Bewertungs-, Performance-, Risiko- oder
Reasoning-Engine; keine unnötigen Tabellen, Frameworks oder Abstraktionsschichten; keine nachträgliche Zuordnung einer Investmentthese ohne
belastbaren zeitlichen und fachlichen Zusammenhang; keine Look-Ahead-Bewertung; keine erfundenen historischen Analysen; keine Laufzeitabhängigkeit
von REAPER-AI; deterministische Befunde und LLM-Interpretation getrennt; wenige gezielte Prüfungen.

### Bestandsaufnahme (Stand v1.6.0, Produktionsdatenbank und `tools/trading/`)

Vorhandene Daten (Produktionsstand, nur lesend geprüft): `transactions` 470 (BUY 299 ab 2016-08-01, SELL 108 ab 2024-01-25, DIVIDEND 49 ab
2023-12-14, COST 10, TRANSFERIN/TRANSFEROUT je 2), `analysis_case` 21, `analysis_step` 179, `portfolio_position` 61, `strategy_assignment` 69,
`swing_campaign` 11, `swing_campaign_event` 22, `market_data` 66 464, `valuation_metrics` 806, `fundamentals` 863, `news` 18 234, `events` 1 273,
`fx_rates` 9 978, `watchlist` 53, `security` 86, `portfolio` 2 (Charlotte, Robert).

| Fachfunktion | vorhandenes Modul/Funktion | reicht für Investment Review aus | tatsächlich fehlend |
|---|---|---|---|
| Investmententscheidungen rekonstruieren (Erstkauf, Aufstockung, Teilverkauf, vollständiger Verkauf, Wiedereinstieg) | `transactions` (`transaction_type`, `transaction_date`, `shares`, `price`, `amount`, `fees`, `taxes`, `currency`, `portfolio_id`), `portfolio_history.transactions`, `portfolio_history.holdings`, `portfolio_position` | ja – die Rohdaten sind vollständig und konsistent (`portfolio_id` nie NULL, `price`/`amount` nie NULL) | keine Funktion, die aus der Transaktionsfolge einen Entscheidungsablauf je Wertpapier und Depot ableitet |
| Engine-Empfehlung gegen tatsächliche Entscheidung stellen | `analysis_case` (`engine_action`, `action`, `status`, `as_of`, `data_as_of`, `trigger`, `supersedes_id`), `analysis_store.list_cases`/`get_case`/`latest_per_security`, `strategy_assignment`, `swing_campaign` | ja – ohne neue Tabelle, über `security_id` und Zeitfenster (`as_of` ≤ `transaction_date`) | keine Zuordnungs- und Fensterlogik; 14 von 21 Cases haben `portfolio_id` NULL und sind nur wertzugeordnet, nicht depotaussagekräftig zugeordnet |
| Investmentthesenentwicklung (ursprüngliche These, Gegenthese, Neubewertung) | `thesis_monitor.changes`/`classify`/`compare_security`/`compare_all`, `viper_reasoning.fingerprint`/`staleness`, `analysis_store.list_cases`, `analysis_case.supersedes_id` | teilweise – Einzelvergleich „letzter Fall gegen heute“ existiert | keine Vergleichskette über mehrere Cases je Wertpapier; `supersedes_id` ist nur 4-mal von 21 gefüllt, die Kette ist also überwiegend nicht dokumentiert |
| Unternehmensqualität und Bewertung im Zeitverlauf | `fundamental_monitor.compare_security`/`compare_all`/`classify`, `valuation_metrics` (806 Zeilen, `as_of_date` 2026-12-01 bis 2026-12-23), `fundamentals` (863 Zeilen, `period_end` 2019-12-31 bis 2026-12-03) | nein für den Bewertungszeitpunkt der Entscheidung | `valuation_metrics` hat keine Historie vor 2026-12-01 → kein Bewertungskennzahlenstand, der dem Entscheidungszeitpunkt zuzuordnen wäre; muss als Datenlücke ausgewiesen werden |
| Performance je Position, Sektor, Strategie | `trading_analytics.performance_pct`/`drawdown_52w_pct`/`annualized_volatility_pct`/`analyze_security_as_of`, `portfolio_history.performance`/`periods`/`price_eur`/`portfolio_history`, `portfolio_scope` | ja für die Kennzahlen selbst | keine Aggregation der Beiträge je Strategie/Sektor, keine Trennung realisiert/unrealisiert je dokumentierter Entscheidung |
| Dividenden | `transactions.transaction_type = 'DIVIDEND'` (49 Zeilen, alle mit `amount`) | ja – Dividenden sind ein eigener, getrennt erfassbarer Typ | keine Aggregation je Position/Zeitraum; keine Funktion, die Dividende von Kursentwicklung trennt |
| Währungseffekte | `fx_resolver.resolve_fx_rate`, `fx_rates` (9 978 Zeilen, `base_currency` durchgehend EUR, Quote USD/AUD/GBP/KRW/CAD/DKK/CHF/JPY/CNY/NZD), `portfolio_history.price_eur`, `Backfill-TradingFXRatesECB.py` | ja, aber nur als Ableitung – es gibt keine separate FX-Effekt-Spalte in `transactions` | Abdeckung ist ungleichmäßig (CNY/NZD erst ab 2026-12-01, CHF ab 2025-02-11, JPY ab 2025-04-24, CAD ab 2022-10-05); alle Transaktionen sind in EUR, der FX-Effekt muss je Paar und Zeitraum nachgewiesen und als lückenhaft gekennzeichnet werden |
| Long-Term- und Swing-Investments getrennt betrachten | `strategy_assignment` (69 Zeilen, `effective_from` 2026-09-22 bis 2026-12-16), `swing_campaign` (11), `swing_campaign_event` (22), `strategy_config` | nein für eine historische Trennung | `effective_to` ist in keinem der 69 Zuordnungen gefüllt und keine Kampagne ist `closed` → die Strategiezuordnung hat kein dokumentiertes Ende; frühere Käufe sind keiner Strategie zuzuordnen |
| Entscheidungsqualität getrennt vom Ergebnis | `investment_decision_support.build_investment_decision_support`, `decision_engine`, `strategy_config`, `candidate_decision` | teilweise – nur als Ist-Zustand/Empfehlung | keine rückblickende Bewertung einer Entscheidung angesichts der damals verfügbaren Informationen, keine Kennzeichnung wiederkehrender Muster |
| Cockpit, Web- und Chat/MCP-Zugang | `monitoring_cockpit.cockpit`, `web/app.py` (`/api/views/*`, `/api/read/{tool}`), `web/pages.py`, `web/static/js/`, `mcp-tools/trading_sqlite.py`, `mcp-tools/tool_policy.py` | ja als Muster | `tools/trading/review_cockpit.py`, der Endpunkt `/api/views/review`, die MCP-Methode und deren Klassifizierung als READ |
| Depot-Scoping und Datenqualität | `portfolio_scope.scope`, `portfolio_context`, `data_freshness`, `Audit-TradingDataQuality.py` | ja | keine Sicht, die Datenlücken je Entscheidung als Befund ausweist |

**Ausdrückliche Befunde zu den drei Leitfragen**

1. *Zeitliche Gegenüberstellung Engine-Empfehlung gegen tatsächliche Transaktionen:* **ja, ohne neue Tabelle darstellbar.** `analysis_case` trägt
   `engine_action`/`action` mit `as_of`/`data_as_of`, `transactions` trägt `transaction_date` und `portfolio_id`; die Zuordnung erfolgt über
   `security_id` und das Zeitfenster „letzter vor der Transaktion liegender Case“. Grenze: die Gegenüberstellung ist nur für den Zeitraum ab
   2026-10-24 (erster Case) bzw. ab 2026-09-22 (erste Strategiezuordnung) aussagekräftig; 14 von 21 Cases haben `portfolio_id` NULL und sind
   damit depotscharf nicht zuordenbar.
2. *Dividenden und Währungseffekte getrennt erfassbar:* **Dividenden ja** (eigener `transaction_type`, 49 Zeilen, vollständig mit `amount`);
   **Währungseffekte nur als Ableitung** – es gibt keine FX-Effekt-Spalte, der Effekt muss über `fx_rates`/`fx_resolver` je Währungspaar und
   Zeitraum berechnet und mit der tatsächlichen Abdeckung gekennzeichnet werden.
3. *Historische Datenlücken:* **ja, und sie sind groß.** Erster `analysis_case` ist 2026-10-24, erste Transaktion 2016-08-01: **454 von 470
   Transaktionen (96,6 %) liegen vor dem ersten Analysefall**; Transaktionen zu 44 von 56 Wertpapieren haben überhaupt keinen Analysebezug
   (368 Transaktionen). `valuation_metrics` beginnt erst 2026-12-01, `news` 2026-07-03, `events` 2024-12-23, `strategy_assignment`/`swing_campaign`
   2026-09-22. Nur `market_data` (ab 2016-08-01) und `fundamentals` (ab 2019-12-31) reichen über den gesamten Entscheidungszeitraum zurück.
   Konsequenz: ein Review kann für frühe Entscheidungen allenfalls Preis- und Fundamentaldaten, keine Engine-Empfehlung und keine These gegenprüfen.

Tatsächlich fehlend: die Rekonstruktion des Entscheidungsablaufs und die Gegenüberstellung Empfehlung/Entscheidung (IR02), die Thesenentwicklung
über mehrere Cases (IR03), die Beitragsaggregation je Strategie/Sektor mit getrennter Divenden- und FX-Wirkung (IR04), die Bewertung der
Entscheidungsqualität ohne Scores (IR05) sowie die Review-Ansicht samt MCP-Werkzeug (IR06). Alles andere ist Wiederverwendung vorhandener
Funktionen; es ist keine neue Tabelle und keine neue Engine erforderlich.

### Abgrenzung

- Keine neue Datenbanktabelle und keine Migration; Review-Befunde bleiben Rechnungen im Speicher bzw. Ableitungen vorhandener Tabellen.
- Keine künstlichen Qualitätsscores, keine Gesamtbewertung, keine automatische Rangfolge und keine automatische Änderung der Investmentstrategie.
- Keine nachträgliche Zuordnung einer Investmentthese ohne belastbaren zeitlichen und fachlichen Zusammenhang; fehlende historische Stände werden
  als Datenlücke ausgewiesen, nicht rekonstruiert oder erfunden.
- Keine Look-Ahead-Bewertung: eine Kennzahl darf nur Informationen des Entscheidungszeitpunkts verwenden.
- Keine automatische Orderausführung und keine Buchung; keine zweite Bewertungs-, Performance-, Risiko- oder Reasoning-Engine.
- Bestehende Grenzen und Zielbänder aus `strategy_config.py` bleiben unverändert; der Review macht Abweichungen sichtbar, verhindert nichts.

### Arbeitspakete (sequenziell)

Reihenfolge: IR01, IR02, IR03, IR04, IR05, IR06, IR07, IR08. IR07 (Monitoring-Ladezeit) ist ein eigenständiger, messbarer Auftrag und wird nach IR06
ausgeführt, damit die Messung den Stand mit der neuen Review-Ansicht erfasst.

**IR01 – Bestandsaufnahme.** Vorhandene Daten und Module nur lesend prüfen, Befund in ROADMAP.md festhalten. *Abnahme:* erledigt. *Ergebnis:* dieser
Abschnitt; `python -m unittest discover` bleibt unverändert bei 34 Tests OK; keine Codeänderung außer ROADMAP.md.

**IR02 – Investmententscheidungen rekonstruieren.** Neues lesendes Modul `tools/trading/investment_review.py`: Entscheidungsabläufe aus
`transactions` je Wertpapier und Depot, gegenübergestellt den zeitlich vorhergehenden `analysis_case`-Einträgen sowie `strategy_assignment`/
`swing_campaign`; Empfehlung und getroffene Entscheidung als getrennte Felder.

**IR03 – Entwicklung der Investmentthesen.** Ursprüngliche These, daraus abgeleitete Gegenthese und spätere Neubewertungen vergleichen;
Veränderungen bei Unternehmensqualität, Bewertung und Portfolio-Eignung gegen den ursprünglichen Analysestand; fehlende historische Stände als
Datenlücke ausweisen.

**IR04 – Performance- und Beitragsanalyse.** Entwicklung seit Kauf bzw. dokumentierter Entscheidung, realisierte und unrealisierte Ergebnisse,
Dividenden und Währungseffekte soweit belastbar getrennt, Beiträge je Position, Sektor und Strategie, getrennt für Long-Term und Swing;
ausschließlich vorhandene Berechnungen wiederverwenden, keine Look-Ahead-Bewertung.

**IR05 – Entscheidungsqualität.** Je Entscheidung die Angesichts-der-damaligen-Informationen-Betrachtung, Abweichung Analyse/Handlungsempfehlung/
Transaktion und wiederkehrende Muster mit Belegzeitpunkten; keine Scores, keine automatische Strategieänderung.

**IR06 – Investment-Review-Cockpit.** Lesendes Kompositionsmodul `tools/trading/review_cockpit.py` mit `cockpit()` nach dem Muster von
`monitoring_cockpit.py`, MCP-Methode `get_investment_review_cockpit` (READ in `tool_policy.py`), Web-Endpunkt `/api/views/review` im
Warm-Paper-Design, Einzeldepot und Gesamtportfolio durchgängig, Verlinkung auf die ursprünglichen `analysis_case`-Analysen. *Abnahme:* erledigt.
*Ergebnis:* Review-Ansicht vollständig gerendert (Screenshot `docs/images/web-review.png` mit fiktiven Demodaten); MCP-READ-Werkzeug
`get_investment_review_cockpit` für Einzeldepot und Gesamtportfolio geprüft; `python -m unittest discover` bei 56 Tests OK.

**IR07 – Monitoring-Ladezeit optimieren.** Die unter v1.6.0 beobachteten ~39 Sekunden für `/api/views/monitoring` reproduzierbar messen, Ursache je
Block benennen und ausschließlich durch Wiederverwendung vorhandener Ergebnisse innerhalb eines Laufs optimieren; Ladezeit vorher/nachher
vergleichen. Keine neue Cache-, Datenbank- oder Hintergrunddienstarchitektur ohne nachgewiesenen Bedarf. *Abnahme:* erledigt.
*Ergebnis:* Messung gegen eine Kopie der Produktions-DB (`data/tmp/ir07_before.db`, 28.9 MB, 7 Investmentthesen) mit Zeitmessung je Block
(`thesis_monitor`, `fundamental_monitor`, `portfolio_monitor`, `event_monitor`, `revaluation_trigger`) über `monitoring_cockpit.cockpit()`.
Befund: die Ursache ist keine fehlende Indexstruktur und kein Mehrfach-Verbindungsaufbau — das Cockpit öffnet bereits **eine** Verbindung —
sondern Mehrfachberechnung desselben Portfolio-Kontexts: `viper_reasoning.gather()` wurde je Wertpapier aufgerufen und baute dabei
`trading_orchestrator.run_trading_orchestrator`, `portfolio_history.holdings`, `sector_overview.build_sector_overview`,
`_construction_context` und `build_investment_decision_support` **pro Wertpapier neu**; dazu ein N+1-Zugriff
(`analysis_store.list_cases` je Wertpapier). Ein Lauf über 7 Wertpapiere rief `analysis_engine.build_analysis_snapshot` **6678** mal auf.
Optimierung ausschließlich durch Wiederverwendung innerhalb eines Laufs: run-gebundener Memo (`viper_reasoning.run_memo()`,
ContextVar) für Orchestrator-Lauf, Holdings, Sektorübersicht, Konstruktionskontext und je-Wertpapier-Snapshot; `monitoring_cockpit.cockpit()`
wickelt alle fünf Blöcke in genau diesen einen Lauf. Keine neue Tabelle, kein Cache-Dienst, kein Hintergrunddienst, keine Indexänderung.
Messwerte (Median): **vorher 51.0 s → nachher 30.8 s** je `cockpit()`-Lauf; `build_analysis_snapshot`-Aufrufe **6678 → 1234**.
Restdauer liegt in den bestehenden Engine-Modulen (`trading_orchestrator` 488, `swing_promotion` 344, `_snapshot_for` 284 Snapshot-Aufrufe),
die je Wertpapier bzw. je Historienstand fachlich getrennte Stände berechnen; eine weitere Reduktion würde diese Module umbauen und wäre
Overengineering. `python -m unittest discover` bleibt bei 56 Tests OK.

**IR08 – Release-Vorbereitung v1.7.0.** README, ROADMAP, CHANGELOG, ARCHITECTURE und Web-Dokumentation aktualisieren, Screenshots der neuen
Review-Ansicht mit fiktiven Demodaten, Windows-Installer nach bestehendem Verfahren, gezielte funktionale Abnahme. Kein Commit/Push/Tag ohne
ausdrückliche Freigabe. *Abnahme:* erledigt. *Ergebnis:* Dokumentation aktualisiert (README.md, ROADMAP.md, CHANGELOG.md, ARCHITECTURE.md,
docs/web.de.md, docs/web.en.md, docs/trading-agent-architecture.de.md/.en.md), Screenshot `docs/images/web-review.png` mit fiktiven Demodaten,
Windows-Installer `deploy/VIPER-AI-Setup-v1.7.0.exe` gebaut, Abnahme in `docs/evaluations/RELEASE-ABNAHME-v1.7.0.md`.
Commit, Push, GitHub Release und PROD-Update stehen weiterhin auf ausdrückliche Freigabe.

## v1.8.0 – Handbuch, Depotstrategie und manuelle Transaktionen

**Status:** abgeschlossen am 24.12.2026 (Release v1.8.0); fachliche und technische Abnahme in `docs/evaluations/ABNAHME-v1.8.0.md` vom Nutzer
angenommen (GO).

**Ziel:** Drei fachliche Ergänzungen auf der bestehenden Architektur: ein vollständiges Anwenderhandbuch in der Weboberfläche (DE/EN), eine
Investmentstrategie je Depot, die alle bestehenden Funktionen tatsächlich verwenden, und die manuelle Erfassung und Korrektur tatsächlich ausgeführter
Transaktionen. Keine zweite Strategie-, Bewertungs- oder Buchungslogik, keine Broker-Anbindung, keine Orderausführung.

### Bestandsaufnahme (Stand v1.7.2)

| Fachfunktion | vorhanden | fehlend |
|---|---|---|
| Strategieparameter | `strategy_config.StrategyConfig` (Zielbänder Long-Term/Swing, Cash-Reserve, Einzelwert-, Sektor-, Korrelationsgrenzen, Swing-Regeln), überall als `StrategyConfig()` erzeugt | Werte je Depot; Anlageziel, Horizont, Ausrichtung und Grundsätze als Text |
| Kapitalplanung | `portfolio_capital_state` je Depot, `metadata.external_funding_available` global | externe Finanzierung je Depot |
| Strategiezuordnung einzelner Wertpapiere | `strategy_assignment` je Depot (Long-Term/Swing) | – (bleibt getrennt von der Depotstrategie) |
| Transaktionen | Import-Pipeline `transaction_import` (Vorschau auf In-Memory-Kopie, Durchschnittskosten, Strategie-/Kampagnen-Initialisierung, Abgleich, Audit), Seite Transaktionen nur lesend | Erfassen, Korrigieren und Stornieren einzelner Transaktionen; Steueraufteilung, Devisenkurs und Nettobetrag |
| Dokumentation | technische Dokumente `docs/*.md`, README | Anwenderhandbuch je Menüpunkt, Hilfe in der Oberfläche |

### Abgrenzung

- Eine additive Tabelle `depot_strategy` (Migration `Migrate-TradingDepotStrategy.py`); NULL = Standardwert. Depots ohne eigene Werte verhalten sich
  wie bisher. Für manuelle Transaktionen keine Schemaänderung (Details in den JSON-Notizen der Transaktion).
- Die Depotstrategie ist die bestehende `StrategyConfig` mit ersetzten Werten; die Gesamtsicht wird aus den Depots zusammengesetzt, nie global überschrieben.
- Manuelle Buchungen laufen durch die bestehende Import-Pipeline (Adapter `manual`); keine zweite Buchungslogik.
- Das Handbuch ist Markdown in `docs/handbook/` (eine Quelle für Repository und Weboberfläche), ohne Dokumentationsframework.

### Arbeitspakete (sequenziell)

**PM01 – Anwenderhandbuch.** Kapitel je Menüpunkt mit Zweck, Oberfläche (Screenshots mit Demodaten), Schritt-für-Schritt-Anleitung, Kennzahlen und
Datenquellen, Interpretation, Beispielen, Zusammenspiel und Fehlerbehebung; Deutsch und Englisch; Menüpunkt „Handbuch“ mit Inhaltsverzeichnis und
Suche, Hilfe-Knopf „?“ je Seite; Teil des Pakets (`viper_ai.handbook`) und damit des Installers.

**PM02 – Investmentstrategie je Depot.** `depot_strategy.py` (Lesen, Konsolidierung, Validierung, Speichern), Seite „Depotstrategie“, Verwendung in
Planner/Kapitalallokation (`trading_orchestrator`, `capital_state`), Entscheidungsunterstützung, Portfolio-Konstruktion, Sektorübersicht,
Intelligence/Chat (`viper_reasoning`, READ-Werkzeug `get_depot_strategy`), Monitoring und Investment-Review (Block „Maßstab: Depotstrategie“).

**PM03 – Manuelle Transaktionsverwaltung.** `manual_transactions.py`: Kauf, Verkauf, Dividende, Depotübertrag; Korrektur und Storno; Steueraufteilung
KapESt/Soli/KiSt/Quellensteuer, Devisenkurs, Nettobetrag mit Plausibilitätsprüfung; Vorschau der finanziellen Wirkung vor dem Speichern;
realisiertes Ergebnis manueller Verkäufe nach Durchschnittskosten, bei jeder Korrektur neu gerechnet; optionale Cash-Anpassung als neuer Cash-Stand.

**PM04 – Fachliche Abnahme.** Handbuch, unterschiedliche Strategien für Charlotte und Robert (auf einer Kopie der Produktionsdatenbank), Nachweis
der Verwendung, alle Buchungsarten, Gebühren, Steuern, Fremdwährung, spätere Korrektur, Depotkontext, Browserabnahme im Warm-Paper-Design;
Regressionstests `tests/test_depot_strategy_transactions.py`.

**PM05 – Release-Vorbereitung.** Version, ROADMAP, README, CHANGELOG, ARCHITECTURE, Handbuch im Installer, Screenshots mit Demodaten,
Windows-Installer, Abnahmebericht.

## v1.9.0 – Risiko- und Stressszenarioanalyse

**Status:** abgeschlossen am 27.12.2026 (Release v1.9.0); RS01–RS06 umgesetzt, Review-Befunde eingearbeitet, fachliche Abnahme und
 Freigabe durch Robert Backhaus am 27.12.2026.

**Ziel:** Ein Depot (oder das Gesamtportfolio) in seiner Risikostruktur nachvollziehbar machen: historische Volatilität, Drawdown mit
 Erholungsdauer, Konzentration, Währungsexposure, Abgleich gegen die individuelle Depotstrategie, Risikobeiträge je Position, frei
 konfigurierbare Stressszenarien und die Frage, wie sich historische Stressphasen auf die heutigen Bestände ausgewirkt hätten. Szenarien sind
 Simulationen, keine Prognosen; sie verändern keine Bestände, Transaktionen oder Cash-Werte.

### Bestandsaufnahme (24.12.2026, Stand v1.8.0)

Vorhanden und wiederzuverwenden (keine Neuimplementierung):

| Fachfunktion | Modul (`tools/trading/`) | Stand und Grenze für die Risikoanalyse |
|---|---|---|
| Depotwert-Historie, zeitgewichtete Rendite, Zeiträume | `portfolio_history.py` (`price_history`, `holdings`, `portfolio_history`, `performance`, `periods`) | vollständig; liefert die Kurs- und Bewertungsreihe, aus der Volatilität und Drawdown berechnet werden |
| Sektor-/Korrelationsgrenzen, Korrelationspaare | `portfolio_risk.py` (`RiskBook.assess`, `load_risk_inputs`, `return_correlation`, `pearson`) | nur als Guard je Kauf im Kapitalplaner; keine Sicht auf die Korrelation der gehaltenen Positionen untereinander, keine Risikobeiträge |
| Effektiv exposure je Unternehmen inkl. ETF-Anteilen | `effective_exposure.py`, `etf_lookthrough.py`, `etf_holdings.py`, `single_name_exposure.py` | vollständig für den Ist-Zustand; keine Doppelzählung über zwei ETFs hinweg, keine Szenario-Anwendung |
| Sektoren mit ETF-Durchschau | `sector_overview.py` | vollständig für den Ist-Zustand; keine Projektion |
| Zusammensetzung, Was-wäre-wenn, Variantenvergleich | `portfolio_construction.py` (`build_composition`, `metrics`, `_correlation`) | vollständig für geplante Umschichtungen; keine Kurs-/Währungs-Schocks |
| Kapitalzustand, Cash, Reserve | `capital_state.py`, `SizingPolicyConfig` | vollständig, je Depot und gesamt |
| Individuelle Depotstrategie | `depot_strategy.py` (`config_for`, `conformity`, `brief`, `validate`) | vollständig seit v1.8.0; `conformity` liefert Zielbänder, findings und `within_strategy` |
| Bewertungskennzahlen, Datenqualität | `trading_analytics.py` (`annualized_volatility_pct`, `drawdown_52w_pct`, `quality_status`) | vollständig; Fenster sind auf 52 Wochen ausgelegt, nicht auf ein freies Datumfenster |
| FX-Auflösung | `fx_resolver.py` (`resolve_fx_rate`, `FXRateResolution`) | vollständig; liefert Kurs, Quelle, Vertrauensstufe und Alternativen |
| Depot-Scoping | `portfolio_scope.py` (`scope`, `unscope`, `current`, `scoped`) | Web durchgängig; Einzeldepot und Gesamt über dieselben Funktionen |

Tatsächlich fehlend (Anlass für v1.9.0):

1. Ein **Risikoprofil** je Depot und gesamt: historische annualisierte Volatilität des Portfoliowerts, maximaler Drawdown mit Erholungsdauer,
   Konzentration nach Position/Unternehmen/Sektor, Währungsexposure aus tatsächlich vorhandenen Kurs- und FX-Daten, Abgleich gegen die
   individuelle Depotstrategie.
2. **Risikobeiträge** je Position auf Basis der vorhandenen Kovarianz-Paare (RS02), getrennt von der Kapitalgewichtung.
3. **Konfigurierbare Stressszenarien** (RS03) und ihre Auswirkung auf Strategie- und Risikogrenzen.
4. **Historische Stressphasen** mit transparent gekennzeichneter Datenlage (RS04), getrennt in tatsächliche Depotentwicklung und
   hypothetische Anwendung historischer Renditen auf heutige Bestände.
5. **Cockpit und MCP-READ-Bereitstellung** (RS05).

### Abgrenzung

- Keine Monte-Carlo-Engine, kein VaR-Modell, keine neue mathematische Infrastruktur ohne nachgewiesenen Bedarf; keine zweite Risiko- oder
  Bewertungsengine, keine neue Datenbanktabelle, keine neue externe Abhängigkeit.
- Nur tatsächlich vorhandene Kurs- und FX-Daten; fehlende Historien werden transparent gekennzeichnet, nicht rekonstruiert.
- Szenarien verändern keine Bestände, Transaktionen oder Cash-Werte; keine automatische Orderausführung.
- Einzeldepot und Gesamtportfolio laufen über `portfolio_scope.py`, nie über eine eigene Scoping-Logik.

### Arbeitspakete (sequenziell)

**RS01 – Risikoprofil.** `tools/trading/portfolio_risk_profile.py`: annualisierte Volatilität aus den Tagesrenditen des Depotwerts
 an Handelstagen (Tage mit gespeicherten Kursen; Fenster 60 Renditetage, Faktor √252), Käufe, Verkäufe und Dividenden herausgerechnet,
 ein Tag mit unbekanntem Fluss ergibt keine Rendite. Maximaler Drawdown mit Erholungsdauer auf dem flussbereinigten Wertindex (ein Verkauf
 ist kein Drawdown). Konzentration nach Position, Unternehmen (inkl. ETF-Anteilen) und Sektor; Währungsexposure nach Notierungswährung mit
 dem verwendeten EZB-Kurs; Abgleich gegen `depot_strategy.conformity`. Einzeldepot und Gesamt über `portfolio_scope`.
 Regressionstests `tests/test_portfolio_risk_profile.py`.

**RS02 – Risikobeiträge je Position.** `portfolio_risk_profile.risk_contributions`: Kapitalgewicht, Volatilität je Position (in ihrer
 Handelswährung), vorhandene Korrelationen (`portfolio_risk.return_correlation`), Anteil an der Portfoliovarianz
 (w_i·(Σw)_i / σ²) und marginaler Beitrag in Prozentpunkten je Prozentpunkt Gewicht, Aggregation nach Sektor und Strategie, getrennt vom
 Kapitalgewicht. Positionen ohne Kurshistorie oder mit fehlenden Korrelationspaaren werden aus der Basis genommen und benannt; `basis` nennt
 den abgedeckten Anteil. Kein Gesamtrisiko-Score, kein VaR. Regressionstests `tests/test_portfolio_risk_contributions.py`
 (handnachgerechnetes Drei-Positionen-Beispiel).

**RS03 – Konfigurierbare Stressszenarien.** `tools/trading/portfolio_stress.py`: Schocks auf den Gesamtmarkt, einen Sektor, einen
 Einzelwert und Währungen gegenüber EUR, frei kombinierbar (Kursfaktoren multiplikativ, dann Währungsfaktor). Sektor- und Einzelwertschocks
 erreichen ETFs über ihre Bestandteile (Look-through aus `effective_exposure`): ETF-Faktor = 1 + Σ Anteil × (Faktor des Bestandteils − 1),
 jeder Bestandteil einmal; ohne Look-through-Daten wirkt nur der Marktschock auf den ETF, die Methode steht je Position. Je Szenario
 projizierter Wert des investierten Vermögens (ohne Cash), absolute und relative Änderung, Wirkung je Position, veränderte Allokation und
 neue Befunde gegen die Depotstrategie. Reine Simulation, keine Persistenz. Regressionstests `tests/test_portfolio_stress.py`.

**RS04 – Historische Stressphasen.** `tools/trading/historical_stress_phases.py`: Finanzkrise 2008, Corona-Crash 2020, Zinswende 2022 und
 ein freier Zeitraum. Zwei getrennte Sichten: (a) die tatsächliche Entwicklung des damaligen Depots aus Transaktionen und gespeicherten
 Kursen (zeitgewichtete Rendite, größter Rückgang auf dem flussbereinigten Index) und (b) die damaligen Kursänderungen auf die heutigen
 Bestände. Eine Position zählt für (b) nur, wenn ihre Kursreihe den Beginn des Zeitraums erreicht und ein EZB-Kurs vorliegt; eine Reihe, die
 erst im Zeitraum beginnt, wird als Teilfenster benannt und nicht verwendet. Keine Ersatzkurse, keine neue Datenquelle. Beschreibung:
 `docs/historical-stress-phases.de.md`; Regressionstests `tests/test_historical_stress_phases.py`.

**RS05 – Risiko-Cockpit und Integration.** Menüpunkt „Risiko & Szenarien“ (`web/static/js/risk.js`, Viewmodel
 `viper_ai/shared/viewmodels/risk.py`, `GET /api/views/risk` mit eigenen Szenarien und freiem Zeitraum als Parameter). Die Nutzlast setzt
 `tools/trading/risk_cockpit.py` aus den drei Modulen zusammen; das MCP-READ-Tool `get_risk_scenarios` liefert sie kompakt (Kennzahlen, Risikobeitrag
 je Position, größte Wirkungen je Szenario, Abdeckung je Phase), `detail=true` vollständig. Die Intelligence-Analyse erhält den Risikokontext
 der analysierten Position (Depotvolatilität, Drawdown, Gewicht und Risikobeitrag der Position, größte Risikotreiber, Nicht-EUR-Anteil).

**RS06 – Fachliche Abnahme, Handbuch und Release.** Berechnungsbeispiele, Depotstrategien, kombinierte Schocks, Browserprüfung,
 Handbuchkapitel DE/EN mit Screenshot aus Demodaten, README/ROADMAP/CHANGELOG/ARCHITECTURE, Deploy-Manifest, Windows-Installer v1.9.0.
 Abnahmebericht `docs/risk-scenario-acceptance.de.md` (ohne Depotwerte).

## v1.10.0 – Data Management & Universal Import

**Status:** abgeschlossen am 27.12.2026 (Release v1.10.0). DM01–DM07 umgesetzt und fachlich abgenommen.

**Ziel:** VIPER ohne Parqet nutzbar machen: alle gewöhnlichen Verwaltungsvorgänge in der Weboberfläche, Übernahme bestehender Depots ohne
vollständige Historie und universelle CSV-Importe auf das vorhandene kanonische Schema. Keine zweite Import-, Buchungs-, Bewertungs- oder
Performance-Engine, keine Broker-API, keine PDF- oder LLM-Belegerkennung.

### DM01 – Bestandsaufnahme (Stand v1.9.0)

Nur in der Weboberfläche Nutzbares zählt als vorhanden; reine CLI- oder Backend-Funktionen sind Lücken.

| Anforderung | Web | Nachweis (v1.9.0) | Lücke → Ergebnis |
|---|---|---|---|
| Depot anlegen und bearbeiten | ja | `web/app.py:234` (`POST /api/portfolios`), `:244`; `web/static/js/settings.js:36` | – |
| Wertpapiere aufnehmen, Stammdaten pflegen | ja | `web/pages.py:168` (`/api/onboarding`), `:193` (`/api/masterdata`); neues Wertpapier per ISIN in `booking.js` | – |
| Kauf, Verkauf, Teilverkauf | ja | `tools/trading/manual_transactions.py` (`build_booking`, `create`), `web/static/js/booking.js` | – |
| Gebühren, Steuern, Brutto/Netto | ja | `booking.js` (`TAXES`, Nettobetrag), Brutto-/Netto-Prüfung in `build_booking` | – |
| Dividenden und Ausschüttungen | ja | `manual_transactions.KINDS` (`DIVIDEND`) | – |
| Tatsächliche Abrechnungswechselkurse | ja | `booking.js` Feld `fx_rate`, Umrechnung in `build_booking` | – |
| Korrekturen und Stornierungen | ja | `web/app.py:336`, `:342` (`/api/manual-transactions/{id}`, `/cancel`) | – |
| Depotüberträge | ja | `manual_transactions._transfer` | – |
| Cash-Bestand, Einzahlung, Auszahlung | nein | nur CLI `Manage-TradingCapitalState.py` (`set_capital_state`) | DM02: Seite **Kapital** |
| Stock-Split | nein | nur CLI `Manage-TradingCorporateActions.py` (`add_stock_split`, Neuaufbau getrennt) | DM02: Seite **Kapital** |
| Anfangsbestand zum Übernahmestichtag | nein | kein Eingabeweg; `TRANSFERIN` ohne Herkunft, Rendite und Review zählen ihn als Zufluss zum Einstand | DM03 |
| Tabellarische Mehrfacherfassung | nein | `booking.js` erfasst genau eine Buchung | DM04 (umgesetzt) |
| Universeller CSV-Import mit Feldzuordnung und Profilen | nein | `transaction_import.parse_canonical_csv` verlangt das feste Schema | DM05 (umgesetzt) |
| Abgleich gegen Broker-Bestände | nein | keine Stelle | DM06 (umgesetzt) |

### DM02 – Manuelle Datenpflege (umgesetzt)

- Neue Seite **Kapital** (`web/static/js/capital.js`): Cash des oben gewählten Depots als neuer Stand, Einzahlung oder Auszahlung; Stock-Split
  mit Vorschau der Positionen aller Depots vorher und nachher. „Prüfen“ schreibt nichts, „Speichern“ nur für die geprüften Werte.
- Fachlogik bleibt im Backend: `Manage-TradingCapitalState.record_cash` (auf `resolve_capital_state` und `set_capital_state`) und
  `Manage-TradingCorporateActions.split_and_rebuild` (`insert_stock_split` und `rebuild_position` in einer Transaktion, Vorschau auf einer
  Kopie im Speicher). Endpunkte `GET/POST /api/capital-state`, `GET /api/corporate-actions/{id}`, `POST /api/corporate-actions/split`.
- Abgelehnt werden: Speichern in der Gesamtsicht (nie still auf „Main“), Auszahlung über den Cash, Ein-/Auszahlung ohne vorhandenen Stand,
  ein Stand älter als der letzte, doppelte Splits. Scheitert der Neuaufbau, bleibt kein Split zurück.
- Die Transaktionsmaske aus v1.8.0 bleibt unverändert und erhält nur die Art „Anfangsbestand (Übernahme)“ (DM03).

### DM03 – Bestandsübernahme (umgesetzt)

- Art **Anfangsbestand (Übernahme)** in der Transaktionsmaske: Zieldepot, Übernahmestichtag, Wertpapier, Stückzahl, Einstandswert oder
  Ø Kaufkurs (das eine ergibt das andere, nie still 0 €), ursprüngliches Kaufdatum, Währung/Devisenkurs, Strategie, Cash zum Stichtag.
- Gespeichert als `TRANSFERIN` über die vorhandene Importpipeline mit Herkunft `opening_takeover` in den Notizen; kein erfundener Kauf,
  `invested_amount` bleibt unberührt. Die Strategie wird über die vorhandene Strategiezuordnung gesetzt; Swing nur mit ausdrücklichem
  Kampagnenstart (frühestens der Stichtag). Abgelehnt, wenn im Depot schon Buchungen des Wertpapiers bis zum Stichtag oder eine frühere
  Übernahme liegen.
- `portfolio_history`: eine Übernahme fließt mit ihrem Marktwert am Stichtag zu, die Kostenbasis bleibt der Einstandswert; ohne Kurs am
  Stichtag ist der Zufluss unbekannt. Sollwert: Bestand 1.000 €, Übernahme mit Einstand 1.000 € und Marktwert 1.500 € → Tagesrendite 0 %.
  Volatilität und Drawdown (`portfolio_risk_profile`) lesen dieselben Zuflüsse. Echte Depotüberträge bleiben unverändert.
- Investment Review: Ereignisart „anfangsbestand“, Hinweis auf die begrenzte Historie mit ursprünglichem Kaufdatum, Ergebnis ab Stichtag.
  Transaktionsliste zeigt „Anfangsbestand“ statt „Einlieferung“.
- Ein Split nach dem Stichtag passt die Stückzahl über die vorhandenen Split-Faktoren an.

**Prüfung DM02/DM03:** 12 neue Tests (`tests/test_dm02_capital_web.py`, `tests/test_dm03_opening_takeover.py`), Gesamtsuite grün; ein
Browser-Durchlauf auf einer migrierten Demo-DB (Depots „Vorsorge“ und „Wachstum“): Cash setzen und einzahlen, Fehlerfall ohne Cash-Stand,
Übernahme mit fehlender Strategie (abgelehnt) und gespeichert, Anzeige in Transaktionen, Portfolio und Review, Split mit Vorschau und
Speichern, zweites Depot unverändert.

### DM04 – Tabellarische Mehrfacherfassung (umgesetzt)

- Transaktionen → **Mehrere erfassen**: Zeilen hinzufügen, bearbeiten, entfernen oder aus der Zwischenablage einfügen (Tabulator oder
  Semikolon, Kopfzeile mit Spaltennamen erlaubt); Depot, Broker und Währung einmal für alle Zeilen; Arten Kauf, Verkauf, Dividende und
  Anfangsbestand (Depotüberträge einzeln).
- `manual_transactions.batch`: jede Zeile läuft durch `create`, also denselben Weg wie eine Einzelbuchung, einschließlich Anfangsbestand.
  **Alle prüfen** bucht alle Zeilen auf einer Kopie der Datenbank (spätere Zeilen sehen die früheren) und zeigt je Zeile Ergebnis oder Fehler
  sowie die Positionen vorher/nachher. **Alle buchen** nur für die geprüfte, unveränderte Tabelle: alles oder nichts; scheitert eine Zeile
  auf der echten Datenbank, wird der Stand vor der Buchung wiederhergestellt.
- Ohne gewähltes Depot abgelehnt. Eine Zeile, die das Depot schon enthält (gleiches Wertpapier, Art, Tag, Stück, Betrag), wird abgelehnt:
  eine zweimal abgeschickte Tabelle bucht nichts doppelt. Zahlen im Format ihrer Spalte (wie DM05); ein mehrdeutiges 1.085 ist ein Fehler.

### DM05 – Universeller CSV-Import (umgesetzt)

- Import → Format **Universelles CSV (Feldzuordnung)**: Datei analysieren (Zeichenkodierung UTF-8/Windows-1252/ISO-8859-1/UTF-16 und
  Trennzeichen erkannt, Beispielzeilen), Spaltenzuordnung vorgeschlagen und änderbar für Datum, Art, ISIN, WKN, Symbol, Name, Stück, Kurs,
  Betrag, Gebühren, Steuern, Devisenkurs, Nettobetrag, Währung, Broker, Referenz, Zieldepot und Notiz; Datums- und Zahlenformat je Spalte;
  Zuordnung der Transaktionsarten; Importprofil speichern und laden; Download einer VIPER-CSV-Vorlage mit fiktiven Beispieldaten.
- `universal_import` schreibt aus den gültigen Zeilen eine kanonische Datei; Prüfung, Entscheidungen, Duplikaterkennung, Importplan,
  Bestätigung und Buchung sind die vorhandenen (`CANONICAL_ADAPTER`, inkrementell: fehlende Zeilen sind keine Löschung). Parqet und
  kanonisches CSV unverändert.
- Nichts wird geraten: Zahlenformat je Spalte (Sollwerte 0,125 und 0.125 → 0,125; 1.234,56 und 1,234.56 → 1234,56; 1.085 allein → Wahl
  nötig), mehrdeutige Datumsformate und unbekannte Arten blockieren bis zur Entscheidung. Einzahlungen, Auszahlungen, Splits, Bonusaktien,
  Zinsen, Stornos und Rückabwicklungen werden nie importiert (Hinweis auf die Seite Kapital bzw. Storno).
- Fehler je Zeile, eine fehlerhafte Zeile bricht die Datei nicht ab. Devisenkurs: Kurs und Brutto in Handelswährung werden in EUR umgerechnet
  (Gebühren, Steuern, Netto in EUR, wie in der Transaktionsmaske); Nettobetrag prüft den Bruttobetrag oder ergibt ihn; leerer Betrag =
  Stück × Kurs. WKN oder Name ohne ISIN werden über bekannte Wertpapiere aufgelöst. Zeilen eines anderen Zieldepots bleiben für einen
  Import mit diesem Depot, unbekannte Depots sind Fehler; das Zieldepot muss ausdrücklich gewählt sein.

**Prüfung DM04/DM05:** 10 neue Tests (`tests/test_dm04_batch_entry.py`, `tests/test_dm05_universal_import.py`), Gesamtsuite grün (139).
Browser-Durchlauf auf einer Demo-DB: deutsche Bank-CSV (Windows-1252, Semikolon) in „Wachstum“ importiert (Einzahlung und Zeilen des Depots
„Vorsorge“ ausgelassen, fehlerhafte ISIN als Zeilenfehler), derselbe Import erneut ohne neue Buchung, dieselbe Datei in „Vorsorge“ nur mit
dessen Zeile; Mehrfacherfassung mit Anfangsbestand, Kauf und Verkauf eingefügt, Fehlerzeile gemeldet, nach Korrektur gebucht, „Vorsorge“
unverändert.

### DM06 – Datenkonsistenz und Bestandsabgleich (umgesetzt)

- Seite **Kapital** → **Abgleich mit dem Broker** (`tools/trading/broker_reconciliation.py`, `POST /api/reconciliation`): Stück und Einstand je
  Position und Cash laut Depotauszug gegen VIPER-AI; Stände „stimmt“, „Abweichung“, „nur beim Broker“, „nur in VIPER-AI“, „unbekannt“;
  mögliche Doppelerfassungen (gleiches Wertpapier, Art, Tag, Stück, Betrag). Nur lesend, keine Ausgleichsbuchung.
- Zusammenspiel der Eingabewege geprüft (Datei, Einzelbuchung, Tabelle, Übertrag, Korrektur, Devisenkurs, Cash; Sollwerte in
  `tests/test_dm06_reconciliation.py`). Zwei Lücken geschlossen: Der universelle Import lässt Zeilen aus, die das Depot auf einem anderen Weg
  schon enthält (eine von Hand erfasste Buchung hat eine andere Uhrzeit und wäre sonst doppelt gebucht worden), und er berechnet für Verkäufe
  ohne Ergebnis in der Datei das realisierte Ergebnis wie eine manuelle Buchung (Durchschnittskosten; vorher 0). Parqet- und kanonischer
  Import unverändert.

### DM07 – Abnahme und Dokumentation (umgesetzt)

Browser-Abnahme auf einer neuen fiktiven Demo-DB: Depot „Wachstum“ in der Oberfläche angelegt, Cash eingezahlt, Kauf einzeln, Teilverkauf,
Vollverkauf und Dividende tabellarisch erfasst (Sollwerte: realisiert 73,30 €, Cash 5.063,85 €), deutsche Bank-CSV (Windows-1252, Semikolon)
und US-Broker-CSV (Komma, Dezimalpunkt, MM/TT/JJJJ, Devisenkurs 1.085 mit Formatwahl) mit Profilen importiert, Profil mit einer zweiten Datei
wiederverwendet, Wiederimport ohne Doppelbuchung, Parqet-Import in „Vorsorge“, Anfangsbestand übernommen, Broker-Abgleich mit Abweichung;
Dashboard, Planner, Monitoring, Review und Risiko für beide Depots und Gesamt ohne Fehler. Handbuch DE/EN (Kapital, Mehrfacherfassung,
universeller Import) mit drei neuen Screenshots, README, CHANGELOG, ARCHITECTURE, Web- und Import-Doku, Deploy-Manifest, Installer v1.10.0.

**Durchführung (27.12.2026):** nach Freigabe durch den Nutzer Release-Commit auf `main`, annotierter Tag `v1.10.0`, Installer
`VIPER-AI-Setup-v1.10.0.exe` mit `SHA256SUMS.txt` als GitHub Release; PROD `C:\tools\Viper-AI` mit dem Setup aktualisiert (Sicherung unter
`backup\update-1.10.0-…`, Daten und Aufgaben unverändert), Weboberfläche danach wieder gestartet und erreichbar, Version 1.10.0.

## v1.7.2 – Installer-Korrektur

**Status:** abgeschlossen am 24.12.2026 (Release v1.7.2); praktische Abnahme in `docs/evaluations/ABNAHME-v1.7.2.md` vom Nutzer angenommen.

**Anlass:** Beim PROD-Update auf v1.7.1 war die Prozessabfrage des Installers ungültiges WQL; die laufende Weboberfläche wurde nicht beendet,
das Setup brach an einer gesperrten Datei ab und hinterließ ein gelöschtes `.venv`.

**Umsetzung (nur `installer/viper-ai.iss`):** vollständiges WQL-Escaping; Prozesse nur dieses Installationsordners; Shutdown-Anfrage an Port 8765
nur, wenn der lauschende Prozess zu dieser Installation gehört; fehlgeschlagene Abfrage bricht vor jeder Änderung ab; `.venv` und `runtime` werden
vor dem Update umbenannt statt gelöscht (gesperrte Datei → Abbruch ohne Änderung, Fehler oder Abbruch während der Installation → alte Ordner
zurück, Erfolg → alte Ordner entfernt). Keine fachliche Änderung, keine Migration, keine neue Abhängigkeit.

**FX-Befund NZD:** Zeitüberschreitung der Quelle beim Lauf vom 23.12.2026; Prüfung beim nächsten regulären Lauf, keine Änderung der FX-Engine
ohne reproduzierbaren Fehler; wird separat beobachtet.

## v1.7.1 – Code Quality & Financial Correctness

**Status:** abgeschlossen am 23.12.2026 (Release v1.7.1); Abnahme in `docs/evaluations/ABNAHME-v1.7.1.md`. Die Restpunkte F-11, F-15, F-17
und F-18 sind abgenommen und bleiben hier vorgemerkt; keine weitere Optimierungs- oder Refactoring-Runde in diesem Release.

**Grundlage:** verbindlicher Audit-Bericht „VIPER-AI Code Quality Audit v1.6.0–v1.7.0“ (Befunde F-01–F-20), Baseline v1.7.0 (`a89ab45`).
Keine neue Analysephase, keine neue Abhängigkeit, keine Datenbankänderung, kein Cache, kein Architekturumbau.

| Paket | Befunde | Ergebnis |
|---|---|---|
| CQ01 Positionsrekonstruktion | F-01, F-02 | vollständige Wiederholung je Depot und Wertpapier mit `apply_cost_basis` und Split-Faktoren; Fenster und Limit wählen nur die Ausgabe; Transfers; nie negative Stückzahl (`verkauf_ohne_bestand`) |
| CQ02 Finanzielle Korrektheit | F-03–F-06, F-16, F-20 | Depot-Historie rechnet Fremdwährung zum EZB-Kurs des Transaktionstags; Positionsperformance = Depot-Historie der Einzelposition (Gebühren, Steuern, Nettodividende, Tage ohne Kurs); Kostenbasis je Depot; Fremdwährungs-Realisiertes nicht als EUR; Währungseffekt nur für die offene Restposition und nur, wenn bestimmbar |
| CQ03 Analysefall und Annahmen | F-07, F-08 | nur abgeschlossene, am Transaktionstag verfügbare, depotpassende Fälle; letzter passender Fall; Annahmen nie automatisch bestätigt/widerlegt |
| CQ04 Tests | F-17 | gezielte Regressionstests mit unabhängig hergeleiteten Sollwerten; zwei Tests, die Fehlverhalten festschrieben, korrigiert; 56 → 81 Tests |
| CQ05 Performance | F-09, F-10, F-14 | Memo-Schlüssel mit Kontext, Konstruktionskontext je Wertpapier abgeleitet; Thesenentwicklung einmal je Cockpit und nur für gehandelte Titel; Neubewertungsauslöser aus den Zeilen desselben Laufs |
| CQ06 Verträge | F-12, F-13, F-18 | Sektorzuordnung statt `security.industry`; Links mit Fall-ID; `gegenrichtung`; `limit` = Anzahl Wertpapiere; `security_id` |
| CQ07 MCP-Antworten | F-11 | Strategiekontext als IDs/Zähler, Qualitätskriterien im Cockpit ohne Belegkopie, Abweichungsliste nur mit zuordenbarem Fall, `security_id`; beide Werkzeuge bleiben mit geschärfter Beschreibung |
| CQ08 Struktur | F-15, F-19 | `staleness` über `fingerprint`, Datumsfilter als Spaltenbereich; Modulaufteilung zurückgestellt (unten) |

**Messung (Kopie einer früheren Produktions-DB-Kopie, nur lesend, Median aus 3 Läufen):** Review-Cockpit Gesamt 6,98 s → 0,98 s, Depot 1
5,15 s → 0,63 s, Depot 2 0,78 s → 0,46 s; Monitoring-Cockpit Gesamt 15,99 s → 7,74 s, Depot 1 15,57 s → 7,80 s, Depot 2 unverändert 1,1 s.
Antwortgröße Review-Cockpit Gesamt 1,38 MB → 0,80 MB, mit `security_id` unter 10 KB.

**Zurückgestellt (mit Begründung):**
- *Aufteilung von `investment_review.py` entlang IR02–IR05 (F-15).* Die Korrekturen haben die Abhängigkeiten zwischen den Teilen verdichtet
  (gemeinsame Ereignisfolge, Fallzuordnung, Kostenbasis); eine Aufteilung jetzt wäre ein reiner Umbau ohne fachlichen Gewinn und würde den
  Abnahmevergleich erschweren. Anlass für später: nächste fachliche Erweiterung des Reviews.
- *Währungseffekt für in EUR gekaufte Fremdwährungstitel.* Ohne Kostenbasis in Handelswährung ist der Effekt nicht belastbar; er wird als
  „nicht verfügbar“ mit Grund ausgewiesen. Eine zweite Kostenbasis in Handelswährung (Kaufbetrag zum EZB-Kurs des Kauftags) wäre möglich,
  ist aber eine fachliche Festlegung und kein Fehler der Berechnung.
- *Realisierte Ergebnisse in Fremdwährung.* Ohne Lot-Historie gibt es keinen belastbaren EUR-Wert; sie werden in Originalwährung gezeigt.
- *Helferduplikate (`_num`, `_day`, `_default_db`) und Paketierung von `tools/trading/` (F-15, F-18).* Kosmetisch bzw. ohne konkreten Anlass.
- *Restlaufzeit des Monitoring-Cockpits.* Liegt im Orchestrator- und Snapshotlauf der bestehenden Engine; weitere Reduktion nur mit Umbau dieser Module.
- *Installer-Prozessabfrage.* Behoben in [v1.7.2](#v172--installer-korrektur).

## Etappen (abgeschlossen)

### M0 – Bestand und Architekturgrenzen (P0) – erledigt

**Aufgaben**
- Vorhandene Module und Datenflüsse der v0.6.0 erfassen: Qt, Engine, SQLite, Scheduler, Datenquellen, Analysefunktionen.
- Klären, wo UI und Business-Logik gekoppelt sind.
- Wiederverwendbare Funktionen und notwendige API-Schnittstellen festlegen.
- Bestehende Berechnungskonventionen für Depotwert, Performance, FX und historische Zeitreihen dokumentieren.

**Abnahme:** Bestandsübersicht, Modulgrenzen und Migrationsliste liegen vor; keine funktionsgleiche Neuentwicklung eingeplant.

**Ergebnis**
- Bestandsübersicht, Kopplungen und Berechnungskonventionen: [ARCHITECTURE.md, Abschnitt 2](ARCHITECTURE.md#2-ausgangsstand-v060-historisch).
- Die Qt-Oberfläche enthält keine Fachlogik. Sie liest ausschließlich über die MCP-Fassade `trading_sqlite.Tools`; ihre View-Modelle
  (`gui/viewmodels/`) und die Dienste für Scheduler, Ollama und Einstellungen sind Qt-frei und werden vom Web weiterverwendet.
- Die Web-API ruft dieselbe Fassade im eigenen Prozess auf, mit derselben Tool-Policy wie die Qt-GUI (READ + `GUI_ACTIONS`).
- Fehlend und für M2/M3 neu nötig (keine Doppelung, es gibt sie nirgends): Transaktionsliste, Kursverlauf je Wertpapier und Depotverlauf
  aus Transaktionen. Sie kommen als ein rein lesendes Engine-Modul nach `tools/trading/`, nicht in die Endpunkte.
- Datenlage für Zeitreihen: Transaktionen reichen weiter zurück als Tageskurse und EZB-Kurse; ein Depotwert in EUR ist nur ab dem Tag
  belastbar, an dem jede gehaltene Position einen Kurs und einen EZB-Kurs hat. Davor zeigt der Verlauf nur das investierte Kapital.

**Migrationsliste Qt → Web**

| Qt-Workflow | Quelle | Ziel |
|---|---|---|
| Dashboard: Portfolio, Allokation, Cash, External Funding, Planner-Status, Entries, Blocker | `run_trading_orchestrator`, `database_status` | M2 |
| Planner / Actions: Engine-Aktionen, geplante und zurückgestellte Entries, Sektor-/Korrelationsrisiko | `run_trading_orchestrator` | M3 |
| Watchlist: Tabelle, Filter, Sortierung | `get_watchlist` | M3 |
| Watchlist: hinzufügen, entfernen, Priorität, Strategie, Sektor | `add_watchlist_candidate`, `remove_watchlist_candidate`, `set_watchlist_priority`, `set_security_strategy`, `set_security_sector` | M3 |
| Watchlist: neues Wertpapier aufnehmen (Prüfen, Anlegen) | `onboard_security` | M3 |
| Sektoren: Treemap, Sektor-, Positions- und ETF-Tabelle | `get_sector_overview` | M3 |
| Sektoren: Einzelwertrisiko mit Treemap | `get_effective_exposure` | M3 |
| Tasks: sieben Scheduler-Tasks, Datenstand, Jetzt ausführen, Log-Ende, ETF-Datenstand | Windows Task Scheduler, `get_data_freshness` | M3 |
| Import: Prüfen, offene Punkte entscheiden, Importieren, Abgleich | `check_transaction_import`, `import_transactions` | M3 |
| Chat: lokales Modell mit READ-Tools | Ollama, Tool-Loop | M3 |
| Diagnostics / Settings: Status, Pfade, Tool-Klassifikation, Einstellungen | `database_status`, Einstellungsdatei | M3 |
| Neu: Positionsdetail, Kursverlauf, Transaktionshistorie, Depotverlauf | neues Modul `portfolio_history.py` | M2/M3 |

### M1 – Dünne Web-API (P0; nach M0)

**Aufgaben**
- FastAPI als lokale HTTP-Schicht anbinden.
- Endpunkte für Depotübersicht, Positionen, Transaktionen, Performance, Watchlist, Marktdaten und bestehende Analyseergebnisse bereitstellen.
- Berechnungen in der vorhandenen Engine belassen; keine Geschäftslogik in Endpunkten duplizieren.
- Server-Sent Events (SSE) für länger laufende Aktionen und Statusmeldungen nur bei Bedarf ergänzen.

**Abnahme:** API-Werte stimmen mit den bestehenden VIPER-Berechnungen überein; bestehender Scheduler läuft weiter.

**Ergebnis**
- `web/app.py` (FastAPI, nur 127.0.0.1), `web/engine.py` (Fassade `Tools` im Prozess, nur READ + `GUI_ACTIONS`), Start `viper-ai-web`
  bzw. `python -m web`, Extra `web` (`fastapi`). Endpunkte: [docs/web.de.md](docs/web.de.md#3-api).
- Neues, rein lesendes Engine-Modul `tools/trading/portfolio_history.py`: Bestände mit Einstandswert, Transaktionen, Tageskurse,
  Depotverlauf. Der Kostenschritt des Imports ist dafür als `transaction_import.apply_cost_basis` herausgelöst (unverändertes Verhalten).
- Geprüft gegen die Produktionsdatenbank (nur lesend): API-Depotwert = Wert von `build_portfolio_context`, Einstandswert des
  nachgespielten Verlaufs = Summe `remaining_cost_basis`. Scheduler und MCP-Server unverändert.
- SSE: noch kein Bedarf; kommt mit den ersten länger laufenden Aktionen (Tasks, Analysen).

### M2 – Portfolio-Dashboard (P0; nach M1)

**Aufgaben**
- Lokal bereitgestelltes Webfrontend mit Navigation und responsivem Dashboard umsetzen.
- Kennzahlen: aktueller Depotwert, investiertes Kapital, absoluter/relativer Gewinn und Verlust, Tagesänderung; Performance-Kennzahlen nur soweit Daten und Berechnung sie belastbar tragen.
- Depot- und Kapitalentwicklung mit Zeitraumfiltern, Top-/Flop-Positionen und Allokation anzeigen.
- Charts für Portfolioverläufe und geeignete Finanzzeitreihen integrieren.
- Datenstand, Währung und Berechnungsbasis sichtbar machen.

**Abnahme:** Mit echten VIPER-Daten nutzbare Portfolioübersicht; Kennzahlen fachlich konsistent.

**Ergebnis**
- Seite `web/static` (HTML, CSS, JavaScript-Module, ohne Build-Schritt), dunkles Theme mit dem VIPER-Logo; ECharts und Lightweight Charts
  liegen lokal unter `web/static/vendor`. Seiten: [docs/web.de.md](docs/web.de.md#5-seiten).
- Mit der Produktionsdatenbank im Browser geprüft (nur lesend): Depotwert, Einstand, Tagesänderung und Allokation stimmen mit Engine
  und Sektorseite überein, der Planner-Block mit dem Desktop-Dashboard; Kursverlauf mit Transaktionsmarkern.
- Nicht gezeigt, weil nicht belastbar: Marktwert vor dem ersten vollständig bewertbaren Tag (fehlende EZB-Kurse), zeitgewichtete Rendite (keine Ein-/Auszahlungsdaten).
  Ein Backfill älterer EZB-Kurse würde den Marktwertverlauf verlängern.

### M3 – Qt-Funktionsparität (P0; nach M2)

**Aufgaben**
- Positionseinzelansichten, Kursverlauf, Watchlist, Transaktionshistorie und bestehende Analysen im Web anbieten.
- Bestehende Einstellungen und Bedienaktionen übernehmen, soweit sie im Alltag benötigt werden.
- Workflow-Liste der heutigen Qt-Oberfläche Punkt für Punkt gegen den Webstand prüfen.
- Qt bis zur bestätigten Parität weiter verfügbar halten.

**Abnahme:** Alle betriebsnotwendigen Qt-Workflows funktionieren im Browser, ohne Verlust vorhandener Daten oder Funktionen.

**Ergebnis** (Endpunkte `web/pages.py`, `web/chat.py`; Seiten [docs/web.de.md](docs/web.de.md#5-seiten))

| Qt-Workflow | Web | Prüfung |
|---|---|---|
| Dashboard | erledigt (M2) | Browser, echte Daten |
| Planner / Actions | erledigt | Browser, echte Daten |
| Watchlist: Tabelle, Filter, Sortierung | erledigt | Browser, echte Daten |
| Watchlist: hinzufügen, entfernen, Priorität, Strategie, Sektor | erledigt | Test (synthetische Datenbank) |
| Neues Wertpapier aufnehmen | erledigt | Test (Prüfen schreibt nichts, Anlegen danach) |
| Sektoren und Einzelwertrisiko mit Treemaps | erledigt | Browser, echte Daten |
| Tasks: Datenstand, Jetzt ausführen, Log, ETF-Datenstand | erledigt | Browser, echte Daten (ohne Start eines Produktionstasks) |
| Import: Prüfen, Entscheidungen, Importieren, Abgleich | erledigt | Test (ohne Token kein Import) |
| Chat mit READ-Tools | erledigt | Test mit Fake-Ollama (Aktionen werden abgelehnt) |
| Diagnostics / Settings | erledigt | Browser |
| Positionsdetail, Kursverlauf, Transaktionshistorie | erledigt (M2) | Browser, echte Daten |

- Nicht übernommen, weil im Web ohne Funktion: „MCP neu starten“ (das Web nutzt keinen MCP-Kindprozess), Fenstergeometrie.
- In einem Repository-Checkout liest die Engine die privaten Dateien (`*_local.json`) aus `tools/trading/universe`, wie bisher; nur die
  pip-Installation liest sie aus dem Runtime-Root.

### M4 – VIPER-spezifische Reasoning-Orchestrierung (P1; Entwurf parallel ab M1)

**Aufgaben**
- Fachlichen Analyseprozess definieren: Beobachten → quantitative/qualitative Analyse → Hypothesen/Gegenhypothesen → Abwägung → Handlungsvorschlag → Wiedervorlage.
- Deterministische Berechnungen klar von LLM-Interpretation trennen.
- Analyseauftrag, Datenzeitpunkt, Quellen/Evidenz, Annahmen, Gegenargumente, Unsicherheiten und Ergebnis nachvollziehbar speichern.
- Zunächst einen kompletten End-to-End-Analysefall implementieren; nur bei erwiesenem Nutzen weitere Spezialagenten einführen.
- Gezieltes, bedarfsabhängiges Reasoning statt dauerhaftem Agent-Loop verwenden.
- Prozesse bei neuen Kursen, Unternehmensmeldungen oder Portfolioänderungen gezielt erneut auswertbar machen.

**Abnahme:** Ein Analyseauftrag wird nachvollziehbar ausgeführt, gespeichert, überprüft und mit aktualisierten Daten erneut bewertet; keine automatische Orderausführung aus einem LLM-Ergebnis.

**Ergebnis** (Architektur: [ARCHITECTURE.md, 4.4](ARCHITECTURE.md#44-reasoning-orchestrierung--eigenständig-für-viper))
- Ein vollständiger Analysefall je Wertpapier mit LangGraph (Vorgabe): Beobachten, Datenlage, quantitativ und qualitativ parallel, These und
  Gegenthese, Belegprüfung mit Rücksprung, Risiko- und Portfoliokontext, Vorschlag, deterministische Prüfung, Speicherung.
- Recovery über den SQLite-Checkpointer von LangGraph; Neubewertung über den Fingerabdruck der Eingangsdaten und `supersedes_id`.
- Web-Endpunkte `/api/intelligence/*` (Analyse starten, fortsetzen, lesen). Geprüft (damals mit Tests, die mit der dauerhaften Testsuite entfernt wurden): kompletter Fall,
  Rücksprung bei erfundenen Belegen, Wiederaufnahme nach Modellfehler, Prüfung des Vorschlags, Neubewertung, Lauf über das Web mit Fake-Ollama.
- Auf einer Kopie der Produktionsdatenbank mit einem geskripteten Modell geprüft (Abbruch bei `decide` und Wiederaufnahme ab dem
  Checkpoint). Ein Lauf mit dem echten lokalen Modell steht aus: Ollama war während der Umsetzung nicht erreichbar.
- Betrieb: `viper-ai run Migrate-TradingAnalysisCases.py --write` lief am 24.10.2026 auf der Produktionsdatenbank (additiv; ohne die
  Tabellen schreibt die Analyse nichts und die Seite nennt den Befehl).

### M5 – Intelligence-Cockpit (P1; nach M4)

**Aufgaben**
- Aktive Investmentthesen, Analysen, Handlungsvorschläge und deren Gültigkeits-/Datenstand darstellen.
- Evidenz, Gegenargumente, Unsicherheit, Risikobeitrag und Portfoliokontext einsehbar machen.
- Analysehistorie, laufende Prozesse, letzte Ereignisse und bei Bedarf detaillierte Reasoning-/Tool-Protokolle verfügbar machen.
- Klare Trennung zwischen Empfehlungen, bestätigten Nutzeraktionen und tatsächlichen Transaktionen beibehalten.

**Abnahme:** Jede Empfehlung lässt sich ihrer Analyse, ihren Eingangsdaten und dem Bewertungszeitpunkt zuordnen.

**Ergebnis** (`web/static/js/intelligence.js`, Seite [docs/web.de.md](docs/web.de.md#5-seiten))
- Übersicht: Analyse starten (Wertpapier aus Bestand und Watchlist, optionale Frage), aktive Thesen mit Vorschlag, Engine-Aktion, Konfidenz,
  Datenstand, Gültigkeit und Neubewertungsgründen („Neu bewerten“ startet den Folgefall), Analysen und Prozesse mit Status (läuft,
  unterbrochen, fehlgeschlagen mit „Fortsetzen“), letzte Ereignisse des Market-Intelligence-Reports.
- Analysedetail: Vorschlag und Engine-Aktion nebeneinander, These und Gegenthese mit verlinkten Belegen, Annahmen, Unsicherheit,
  Datenlücken, Belegprüfung, Meldungslage, Risiko- und Portfoliokontext, Kennzahlen, Belegkatalog, Schrittprotokoll mit Ausgabe und Fehlern.
- Trennung: Der Vorschlag ist als „keine Order, keine Buchung“ markiert; tatsächliche Transaktionen seit der Analyse stehen getrennt daneben.
- Im Browser auf einer Kopie der Produktionsdatenbank geprüft (eine Analyse mit Abbruch und Wiederaufnahme).

### M3a – Integrierte Aufgabenverwaltung – verworfen (24.10.2026)

Der am 24.10.2026 eingeführte integrierte APScheduler im Web-Prozess (`web/scheduler.py`, `job_store.py`, `Migrate-TradingScheduler.py`) wurde am
selben Tag wieder entfernt: Für sieben lokale Jobs braucht es keine zweite Scheduler-Wahrheit in SQLite neben der Windows-Aufgabenplanung. Ersetzt
durch M7 (Taskdefinitionen in VIPER, Betriebssystem-Scheduler als Deployment-Ziel). Die Tabellen `scheduled_job` / `job_run` liegen ungelesen in der
Produktionsdatenbank. Produktion seit 24.10.2026 (Commit `708515b`) ohne integrierten Scheduler.

### M3b – Depotwert-Graph mit vollständiger Historie (P1; nach M3a)

**Aufgaben**
- Ursache der Begrenzung des Depotwert-Graphen prüfen (Anzeige, Abfrage oder fehlende historische Daten).
- Zeiträume 1M, 3M, 6M, 1J, 3J, 5J und MAX; MAX zeigt die gesamte tatsächlich verfügbare Depothistorie.
- Fehlende historische Werte nur aus Transaktionen, historischen Kursen und FX-Daten rekonstruieren, nie schätzen; Lücken im Chart zeigen.
- Ein- und Auszahlungen bei der Performance berücksichtigen; Depotwert und Performance sind getrennte Kennzahlen.
- Keine neuen Tabellen, Frameworks oder Dienste ohne Bedarf; wenige gezielte Tests.

**Abnahme:** Depotwertentwicklung von der ersten verfügbaren historischen Bewertung bis heute, ohne künstliche Grenze.

**Ergebnis**
- Ursache: Die „drei Monate“ waren nur die Vorauswahl der Anzeige; die Abfrage liefert seit M1 alle Tage ab der ersten Transaktion.
  Der Depotwert selbst fehlt aber dort, wo EZB-Kurse fehlen (die Datenbank hatte sie nur für die letzten Wochen, mit Lücken: der tägliche
  Task holt nur den jeweils letzten Kurs) und wo Tageskurse fehlen (Yahoo-Backfill zwei Jahre; früher verkaufte Wertpapiere haben keine).
- Rekonstruktion geprüft (Kopie der Produktionsdatenbank): Mit den amtlichen EZB-Kursen mehrerer Jahre (`Backfill-TradingFXRatesECB.py
  --start-date <Datum> --write`, bestehendes Skript) reicht der lückenlos bewertbare Verlauf deutlich weiter zurück; davor fehlen Kurse
  gehaltener Wertpapiere. Diese Tage bleiben Lücken; nichts wird geschätzt.
- `portfolio_history.portfolio_history` liefert zusätzlich je Tag Nettozufluss (Käufe inkl. Gebühren/Steuern minus Verkaufserlöse) und
  Dividenden sowie je Zeitraum (1M, 3M, 6M, 1J, 3J, 5J, MAX) Depotwert-Änderung, Nettozuflüsse, Dividenden, Ergebnis ohne Zuflüsse und die
  zeitgewichtete Rendite. Die Rendite wird nur über lückenlos bewertete Tage verkettet; ein Zeitraum, der vor den ersten Depotwert reicht,
  sagt „nicht berechenbar“ mit Grund. MAX beginnt beim ersten vollständig bewerteten Tag; der Chart zeigt davor das investierte Kapital.
- Dashboard: Zeiträume 1M bis MAX (Vorauswahl MAX), Kennzahlen des Zeitraums unter dem Chart, Lücken als Unterbrechung der Linie, Hinweis mit
  den fehlenden Kursen und dem EZB-Stand. Keine neue Tabelle, kein neuer Dienst. Test: Zuflüsse sind keine Rendite, Lücken werden nicht überbrückt.
- **Abgeschlossen am 16.12.2026:** Der bestehende Yahoo-Backfill lädt historische Transaktionswerte nun ab der ersten Transaktion je
  Wertpapier (auch für inzwischen verkaufte Positionen); reine Watchlist-Werte bleiben beim bisherigen Zwei-Jahres-Fenster. In PROD wurden
  33.383 Originalkurse ergänzt und die amtlichen EZB-Kurse für USD (ab 01.08.2016), CAD, DKK, CHF, JPY und KRW ab der jeweiligen ersten
  Transaktion nachgeladen. Portfoliodaten und die Berechnungslogik blieben unverändert.
- **Nachprüfung und Abschluss am 17.12.2026:** Die ISIN-, Börsen- und Währungsprüfung korrigierte die Yahoo-Zuordnungen `SDGPEX → ISPA.DE`
  (XETRA/EUR), `SMCIUSD → SMCI` (NasdaqGS/USD), `LYI → LYI.F` (Frankfurt/EUR), `AMYEUR → ID4.F` (Frankfurt/EUR) und
  `NO → NOVO-B.CO` (Nasdaq Copenhagen/DKK); der eine falsche Novo-Quellkurs wurde ersetzt. Dabei wurden weitere 4.947 originale
  Yahoo-Tageskurse ab der jeweiligen ersten Transaktion ergänzt. Der ETF-Datensatz `SDGPEX` ist als ETF berichtigt, und `AMYEUR` führt
  nach der Umbenennung korrekt RecycLiCo Battery Materials. Die FX-Abdeckung wurde gegen die tatsächlichen Kurswährungen geprüft:
  USD ab 01.08.2016 und DKK ab 16.02.2024 decken alle betroffenen Haltezeiträume ab; es bleibt keine FX-Lücke.
  Nachgemessen für USD, CAD, DKK, CHF, JPY und KRW: Es fehlen ausschließlich TARGET-Feiertage, an denen die EZB keinen Kurs
  veröffentlicht; das ist keine Abdeckungslücke, ein Nachladen war nicht nötig.
- **Quellenlücke `LYP6` geschlossen (17.12.2026):** Yahoo führt `LYP6` (ISIN `LU0908500753`) auf allen Listings erst ab Februar 2024; 993 Tage
  ab 01.06.2021 waren deshalb nicht bewertbar. Die Zwischenfolgerung, nur kostenpflichtige Marktdaten kämen infrage, war falsch.
  - Quelle: ARIVA, Handelsplatz Xetra, EUR, unbereinigt, Monatsansichten ab 2017-09
    (`https://www.ariva.de/etf/amundi-core-stoxx-europe-600-ucits-etf-acc/kurse/historische-kurse`, Parameter `month=JJJJ-MM-TT`,
    `currency=EUR`, `clean_split`/`clean_payout`/`clean_bezug=0`; CSV-Export nur mit kostenlosem Konto).
  - Einmaliger Import: 698 Tageskurse vom 01.06.2021 bis 16.02.2024, Datenquelle `ARIVA Xetra`. Kein Backfill stellt diese Zeilen wieder her.
  - Prüfung: 29 gemeinsame Handelstage mit Yahoo ohne Abweichung, kein fehlender Xetra-Handelstag, alle Kaufpreise im Zeitraum innerhalb der
    Tagesspanne.
  - Andere Quellen: boerse.de (kein Xetra, Standardreihe NAV) und finanzpartner.de (nur NAV) ungeeignet; onvista (automatischer Abruf
    untersagt) und fondscheck.de (TLS-Zertifikatsfehler) nicht beurteilt.
- **Vortageskurse ergänzt (17.12.2026):** Bei erster Transaktion an einem Nichthandelstag fehlte der letzte Schlusskurs davor. Importiert
  (Yahoo, USD): `INTC` 14.02.2025 23,60, `SMCI` 14.02.2025 47,91, `ALB` 09.09.2016 76,82. `Backfill-TradingMarketData.py` fragt die Historie
  jetzt fünf Kalendertage vor der ersten Transaktion an (`HISTORY_OVERLAP_DAYS`, gleich der Altersgrenze der Bewertung). An einer Kopie ohne
  diese drei Kurse geprüft: Der Backfill ergänzt sie, kein historischer Kurs geht verloren, der Folgelauf ist inkrementell.
- **Abnahme (Stichtag 17.12.2026, Produktionsdatenbank):** kein unbewertbarer Tag in beiden Depots und im Gesamtportfolio, alle Zeiträume
  berechenbar. Die Performanceberechnung ist unverändert; `tests/test_portfolio_history.py` (5 Fälle) und
  `tests/test_market_data_backfill.py` (Backfill bei erster Transaktion an einem Nichthandelstag) laufen fehlerfrei.
- Sicherungen vor den Importen: `C:\tools\Viper-AI\backup\pre-lyp6-ariva-20261217-140800` und `pre-m3b-vortageskurse-20261217-141301`.
  M3b ist abgeschlossen; die Backfill-Korrektur ist Teil von v1.4.3.

### M3c – ETF-Datentask: Aktualität und Zeitzone (P1; nach M3b)

**Aufgaben**
- Prüfen, warum der ETF-Datenstatus „veraltet“ zeigt, obwohl der letzte Lauf am 24.10.2026 um 11:09 erfolgreich war.
- Prüfen, warum für den Sonntag-11:00-Task der nächste Lauf am 25.10.2026 um 10:00 angezeigt wird.
- Datenzeitstempel, Aktualitätsberechnung, Task-Ergebnisse und Zeitzonenverarbeitung prüfen; Zeitpläne in Europe/Berlin einschließlich
  Sommer-/Winterzeit auswerten, UTC nur als interne Zeitbasis.
- Technischen Task-Erfolg und fachliche Datenaktualität sauber trennen; tatsächliche Ursachen beheben, keine kosmetischen Korrekturen.

**Abnahme:** Status und nächster Lauf des ETF-Tasks stimmen mit Daten und Zeitplan überein; wenige gezielte Tests.

**Ergebnis**
- **Nächster Lauf 10:00 statt 11:00:** `New-ScheduledTaskTrigger -At` legt die Startzeit mit festem Versatz an (`2026-10-16T11:00:00+02:00`).
  Die Aufgabenplanung hält damit die UTC-Zeit fest; nach der Umstellung auf Winterzeit am 25.10.2026 wäre der Task um 10:00 gelaufen
  (Fundamentals 09:00). Windows meldete das selbst so; die Anzeige war richtig, der Zeitplan falsch. Damals behoben in `Manage-TradingTasks.ps1` (heute `viper_ai/tasks/windows.py`, M7):
  Startzeiten werden ohne Versatz angelegt (Ortszeit Europe/Berlin), vorhandene Tasks werden umgestellt (heute: `viper-ai tasks deploy`; nur die
  Startzeit, Uhrzeit, Tage, Anmelde-Auslöser, Aktion und Einstellungen bleiben). In der Produktion waren die Startzeiten bei der Prüfung am
  24.10.2026 bereits ohne Versatz; der Probelauf meldet „unverändert“.
- **„veraltet“ trotz erfolgreichem Lauf:** Der Lauf vom 24.10. 11:09 war technisch und fachlich erfolgreich (fünf Datensätze geschrieben,
  Exitcode 0). Die Produktion zeigt den ETF-Datenstand deshalb als „älter“, nicht „veraltet“: Die iShares-Daten sind aktuell, die
  monatliche Invesco-Liste war beim Lauf älter als die Grenze von 45 Tagen, weil der Anbieter keine neuere geliefert hat; der Task hat sie
  richtig übernommen. „Veraltet“ zeigte die Test-Instanz auf Port 8790: Sie lief aus dem Repository-Checkout,
  der die privaten Dateien (`*_local.json`) neben dem Code sucht, während die Datenbank aus dem Runtime-Root kam; dort fehlten die ETF-Dateien,
  der Datenstand galt als fehlend. Die Web-Oberfläche meldet diese Mischung jetzt im Kopf als Hinweis, statt sie still anzuzeigen.
- Technischer Erfolg (Exitcode des Laufs) und fachliche Aktualität (Datenstand der Dateien) bleiben getrennt angezeigt: Spalte Status gegen
  Spalte Datenstand und die ETF-Tabelle mit Stand je Datensatz.

### M3d – Windows-Tasks per CLI verwalten – überholt durch M7

`viper-ai tasks` entstand als Hülle um `scheduler/Manage-TradingTasks.ps1`; mit M7 verwaltet VIPER die Tasks selbst (Windows und Linux), das
PowerShell-Skript ist entfernt. Übernommene Erkenntnis: Windows PowerShell 5.1 liefert Trigger-Startzeiten in UTC; Startzeiten werden als Ortszeit ohne
Versatz angelegt (DST-fest).

### M6 – Web-Cutover und Qt-Ablösung (P1; nach M3, vorzugsweise nach M5)

**Aufgaben**
- Webfrontend als Standardstart für die lokale Installation unter `C:\tools\Viper-AI` setzen.
- Datenpfade, Start/Stop, Logs und vorhandene Scheduler-Prozesse prüfen.
- Qt erst nach bestätigter Funktionsparität aus dem normalen Installations- und Startpfad entfernen.
- README, ARCHITECTURE.md und ROADMAP.md im selben Änderungsschritt aktualisieren.

**Abnahme:** VIPER ist lokal vollständig im Browser bedienbar; kein Qt für den Regelbetrieb erforderlich. Der Qt-Cutover darf schon nach M3 erfolgen, wenn M4/M5 unabhängig weiterentwickelt werden.

**Ergebnis**
- Standardstart: `viper-ai-gui` (ohne Konsole) startet das Web-Frontend und öffnet den Browser; läuft VIPER schon, wird nur der Browser
  geöffnet. Die Desktop-Verknüpfung (Ziel `viper-ai-gui.exe`) behält ihr Ziel. Ohne Konsole gehen die Ausgaben nach `web.log`.
- Qt entfernt: `gui/app.py`, `gui/views/`, die Qt-Dienste (`mcp_client`, `chat_service`, `background`), `requirements-gui.txt` und die
  Qt-Tests. Das Paket `gui` behält nur die Qt-freien View-Modelle und Dienste, die das Web nutzt. Extra `gui` ist ein Alias von `web`, damit
  der bisherige Installationsbefehl weiter funktioniert. Der klassische Deploy liefert keine GUI mehr aus.
- Datenpfade, Start/Stopp und Logs geprüft: Datenbank und private Dateien über den Runtime-Root, Einstellungen in derselben Datei wie
  bisher, Scheduler damals im Web-Prozess (seit der Korrektur von M3a: Windows-Aufgabenplanung), Doppelstart verhindert.
- Prüfung: vollständige Suiten vor dem Entfernen der dauerhaften Testsuite grün; Installation aus dem Wheel in frischer venv geprüft (Standardstart liefert das Web auf der Root-Datenbank, Doppelstart nutzt die laufende Instanz, Upgrade lässt den Runtime-Root unverändert).
- **Produktion umgestellt am 24.10.2026** nach [docs/web.de.md, Abschnitt 6](docs/web.de.md#6-start-einstellungen-und-produktion):
  Version installiert, zwei additive Migrationen, Autostart, alle sieben Jobs nach einem erfolgreichen Lauf übernommen (Windows-Tasks
  deaktiviert, nicht gelöscht). Vorher gesichert: Datenbank und `sector_map_local.json` im Ordner `backup` des Roots.

### M7 – Task-Wahrheit in VIPER, Windows und Linux, Qt vollständig entfernt (Vorgabe vom 24.10.2026)

**Ziel:** VIPER hält die Definitionen der sieben Tasks und kann sie anzeigen, deployen, bearbeiten, aktivieren/deaktivieren, löschen und
manuell starten, unter Windows und Linux. Keine zweite Task-Wahrheit außerhalb VIPER, kein eigener Scheduler-Prozess, kein Qt.

**Ergebnis**
- `viper_ai/tasks/definitions.py`: die sieben Tasks mit unveränderten Skripten, Argumenten, Zeiten, Zeitlimits und Anmelde-Auslösern;
  Änderungen der Installation in `<root>/scheduler/tasks.json` (Zeitplan, aktiv, gelöscht). `manager.py`: deploy (idempotent, inkl.
  Aktiviert-Zustand, entfernt gelöschte), edit (Definition ändern, dann OS-Task), delete, restore, run (über den Scheduler), status mit
  Abweichungen. `windows.py`: Task-XML aus der Definition (Ortszeit ohne UTC-Versatz, `StartWhenAvailable`, `IgnoreNew`, Zeitlimit,
  angemeldeter Benutzer) über `Register-ScheduledTask`; `linux.py`: systemd-Benutzer-Units (`oneshot`-Dienst, Timer mit `OnCalendar` in der
  lokalen Zeitzone, `Persistent=true`, Markierung, nur eigene Dateien).
- CLI `viper-ai tasks list|status|deploy|edit|delete|restore|run` wählt das Backend nach Betriebssystem; die Web-Seite Aufgaben bearbeitet
  Zeitplan und Aktiv-Schalter, deployt, löscht, stellt wieder her und startet über dieselbe Verwaltung (keine PowerShell im Web).
  `scheduler/Manage-TradingTasks.ps1` ist entfernt.
- Pfade: `runtime_paths.py` kennt die Standards je Betriebssystem (Windows `C:\tools\Viper-AI`, Linux `~/.local/share/viper-ai`),
  Task-Zustand und Einstellungsordner; kein anderes Modul enthält einen Windows-Pfad.
- Qt vollständig entfernt: Ordner `gui/` aufgelöst (View-Modelle und Dienste nach `viper_ai/shared`, `task_service.py` aufgegangen in
  `viper_ai/tasks`), Extra `gui` und Entry Point `viper-ai-gui` entfernt (Standardstart `viper-ai-start` / `viper-ai start`), Einstellungen
  ohne die Felder der Qt-GUI im neuen Ordner `VIPER-AI` (der frühere `TradingAgentGui` wird nur noch gelesen).
- Prüfung (gezielte Tests, nicht dauerhaft): sieben Definitionen; Windows mit echten Test-Tasks (`ViperTest-*`): anlegen, zweiter Deploy
  unverändert, Edit in der Aufgabenplanung sichtbar, externe Änderung wird zurückgesetzt, Delete entfernt den Task, Startzeiten ohne Versatz;
  Linux (WSL Debian, echtes systemd): Units anlegen, idempotent, Edit, externe Änderung, Delete; Web-Endpunkte gegen die Verwaltung; keine
  Qt-Importe, kein PySide/APScheduler im Paket; pip-Installation in frischer venv (`pip check` ok); plattformneutrale Module unter Linux
  importierbar. Probelauf gegen die Produktions-Tasks: einzige Abweichung ist „Aktiviert“.
- Screenshots der Web-Oberfläche mit einer Demo-Datenbank (erfundene Werte) in `docs/images`, eingebunden in `docs/web.*.md`.
- **Produktion umgestellt am 24.10.2026** (Commit `708515b`, Windows-Aufgabenplanung als Backend).

## Fundamental-Score – bewusste Ausnahme

**Status:** umgesetzt (27.12.2026), noch nicht released.

**Ziel:** neben dem Momentum-Score einen getrennten Fundamental-Score ausweisen und Widersprüche zwischen beiden sichtbar machen.

**Ausnahme:** Die Leitlinie „keine neuen Scores“ gilt weiter; der Fundamental-Score ist eine einzelne, ausdrücklich freigegebene Ausnahme.
Er ist eine eigene Perspektive: Er ändert weder `trading_analytics.momentum_score` noch `BUY_SCORE_THRESHOLD`, Einstiegslogik, Ränge oder
Planner-Aktionen, und er wird nie mit dem Momentum-Score zu einem Gesamtscore verrechnet. Ein Gesamtscore bleibt ausgeschlossen.
`fundamental_quality` in `swing_promotion`/`opportunity_view` ist ein Datenqualitätsstatus und bleibt davon getrennt.

**Ausgangslage (geprüft an v1.10.0):** Der Momentum-Score enthält nur Trend, Performance 1/3/6 Monate, RSI und Drawdown (Summe etwa −90
bis +70, Kaufschwelle 20). `valuation_metrics.py` liefert KGV, KUV, KBV, EV/Umsatz, EV/EBITDA, P/FCF und FCF-Rendite auf TTM-Basis. Die
Perspektive „Unternehmensqualität“ (v1.4.0) rechnet Wachstum nur aus der letzten Periode gegen die Vorjahresperiode, bei Quartalen also aus
einem Einzelquartal; der Fundamental-Score rechnet TTM gegen TTM.

**Umsetzung:**

- `tools/trading/fundamental_score.py`: reine Funktion `fundamental_score` (0–100, Komponenten, Abdeckung, Hinweise), `score_conflict`,
  Leser `score_securities` über `valuation_metrics` und die gespeicherten Fundamentals (punktgenau zum Kursdatum der Bewertungszeile).
  Keine neue Tabelle, keine Migration, keine neue Abhängigkeit.
- Gewichte, Bänder und Schwellen zentral in `strategy_config.FundamentalScoreConfig`: Bewertung 35 (KGV, EV/EBITDA, relativ zum
  Sektor-Median ab 5 Vergleichswerten, sonst absolut), Cashflow 25 (FCF-Rendite, FCF/Gewinn), Wachstum 25 (Umsatz, Gewinn; je Rate auf
  ±30 % begrenzt, Rohwert sichtbar, BASE_EFFECT über +100 % oder bei Vorjahresbasis nahe null, keine Rate bei Vorjahresverlust),
  Bilanz 15 (Nettoverschuldung/EBITDA). Unter 60 % Abdeckung `DATA_INSUFFICIENT`.
- Banken und Versicherer (geprüfte Liste `universe/financial_models_v1.json`, sonst Branche Bank/Versicherung): KGV, KBV, Eigenkapitalrendite
  und Wachstum; FCF, EV/EBITDA und Nettoverschuldung entfallen.
- Bekannte Sondereffekte aus `universe/fundamental_special_items_v1.json` werden nur gekennzeichnet (Liste startet leer; Einträge nur mit
  veröffentlichter Quelle).
- Widerspruch: `MOMENTUM_WITHOUT_FUNDAMENTALS` (Momentum ≥ 50, Fundamental < 40), `FUNDAMENTALS_WITHOUT_MOMENTUM` (Fundamental ≥ 60,
  Momentum < 20), Momentum auf seiner eigenen Skala.
- Watchlist (Web-Tabelle und `get_watchlist`) und Opportunity View (`get_opportunity_view`, neuer Parameter `sort_by`): beide Scores in
  getrennten, sortierbaren Spalten, dazu Komponenten, Abdeckung, TTM-Stand und Hinweise. Die Standardsortierung bleibt unverändert.
- Regressionstests `tests/test_fundamental_score.py` (synthetische Daten).

**Startannahmen:** Alle Gewichte, Bänder und Schwellen sind ungetestet. Sie werden nicht so verschoben, dass bestimmte Aktien oben landen.

**Offen:**

- Discovery-Kandidaten, die nicht im Datenbestand sind, haben keine Fundamentaldaten (Status `NOT_IN_DATABASE`); ein Abruf für sie ist nicht
  Teil dieser Änderung.
- Sektor-relative Bewertung greift nur, wo eine Sektor-Gruppe mindestens 5 Werte hat; sonst absolute Bänder (Hinweis `VALUATION_ABSOLUTE`).
- Vorschlag Backtest: nur mit Daten, die zum jeweiligen Zeitpunkt veröffentlicht waren (Sichtbarkeit nach `filing_date` bzw. `fetched_at`, wie
  `valuation_metrics`), Score je Monatsende gegen die Rendite der folgenden 3/6/12 Monate; erst danach Gewichte ändern. Nicht beauftragt.

## Nach v1.0.0

Offen, nicht Teil eines geplanten Release:

- Linux-Backend bisher nur unter WSL Debian mit systemd geprüft, nicht im Dauerbetrieb.
- Tabellen `scheduled_job` / `job_run` des verworfenen M3a liegen ungelesen in der Produktionsdatenbank; kein Schema-Rückbau geplant. Der Installer (v1.5.0) lässt sie unverändert.
- Stammdatenpflege (Seite Stammdaten, `update_security_master`, `lookup_security_master`, kontrollierter Yahoo-Symbolwechsel, Protokoll `security_master_change`): released mit v1.2.0; in der Produktion seit 11.12.2026 installiert und migriert. Ein von Yahoo gemeldeter, eindeutig bestätigter Split lädt die Historie automatisch neu; eine neue SEC-CIK wird gegen die SEC-Tickerliste geprüft. Offen: eine nicht bestätigte Reihenabweichung bleibt eine manuelle Entscheidung über die Seite Stammdaten und wird erst nach 5 Tagen ohne Kurs als „nicht aktuell“ markiert; Splits werden nicht automatisch in `corporate_action` übernommen (Positionen weiterhin über `Manage-TradingCorporateActions.py`); Sektor-Datei und Datenbank sind nicht atomar (Teilerfolg wird ausgewiesen).
- **Datenqualität, separat von v1.3:** Der Fundamentals-Lauf vom 16.12.2026 meldete einen fehlgeschlagenen TSM-IR-Parser, obwohl der isolierte Gesamtlauf mit Exitcode 0 endete. Der ETF-Refresh meldete zuletzt `NOT_THE_FUND` (keine Überlappung mit 505 gespeicherten Equity-Zeilen), ebenfalls bei erfolgreich abgeschlossenem Scheduler-Lauf. Beide Befunde erfordern eine fachliche Quellen-/Parserprüfung, aber keine Scheduler-Änderung und keine automatische Datenkorrektur.

### Technische Wartung für v1.5.0

- **pypdf 7.x:** Migration auf eine dann aktuelle, geeignete und sicherheitsgepflegte 7.x-Version (keine Zielversion vorab festlegen). Breaking Changes prüfen,
  den IR-Import (`Backfill-TradingFundamentalsIR.py`, HENSOLDT und TSMC) und das Entschlüsseln der AES-verschlüsselten Berichte (leeres Benutzerpasswort) nachprüfen.
- **FastAPI:** gezieltes Update auf mindestens die Version, die die Kompatibilität mit der eingesetzten OpenTelemetry-Version sicherstellt (Stand 11.12.2026:
  0.165.2 behebt die Logging-Kompatibilität mit OpenTelemetry 1.46; `mcp` bringt `opentelemetry-api` 1.46.1 mit, gepinnt ist `fastapi==0.162.0`). Den aktuellen Stand
  bei der Umsetzung erneut prüfen. Der offene Dependabot-Gruppen-PR #12 (Pydantic 2.14.4, FastAPI 0.165.2, LangGraph 1.2.25, Checkpoint-SQLite 3.1.3; ersetzt #7)
  ist zurückgestellt; keines der vier Updates ist sicherheitsbedingt (Prüfung 11.12.2026).
- **meteorjson ist eine Übergangslösung:** Fork von orjson durch Trail of Bits, Sicherheitskorrekturen angekündigt bis 31.05.2027. **Spätestens im April 2027
  prüfen**, ob langsmith/langgraph-sdk (und Checkpoint-SQLite ab 3.2.0) eine sicherheitsgepflegte JSON-Implementierung nutzen (gepflegtes orjson, Standardbibliothek
  oder pydantic_core) und die Mindestversionen entsprechend anpassen. Keine eigene JSON-Bibliothek.
- **Vorgemerkt, nicht pauschal in v1.5.0:** FastAPI ≥ 0.165.2 zusammen mit OpenTelemetry 1.46 (dann die Obergrenze `<1.46` entfernen), Checkpoint-SQLite 3.2.0,
  Pydantic- und LangGraph-Update, pypdf 7.x; PR #12 nicht pauschal übernehmen. v1.5.0 (P6) übernimmt davon nur, was ein Sicherheits- oder Build-Bedarf erzwingt.
- **Weitere Abhängigkeiten:** keine vorsorglichen Updates ohne konkreten Sicherheits-, Kompatibilitäts- oder Funktionsbedarf.

## Minimaler Prüfungsumfang

- Konsistenz zentraler Depot-/Performancewerte zwischen Engine und API.
- Ein vollständiger realer Web-Workflow für die jeweils neue Funktion.
- Ein vollständiger Reasoning-Analysefall mit Evidenz und gespeicherter Historie, wenn Intelligence betroffen ist.
- Datenbestand und Startverhalten bei Installation, Update und Umstellung.

Keine pauschale Testquotenvorgabe, keine neue umfangreiche Testinfrastruktur.

## Nicht Bestandteil dieser Roadmap

- Vollständiger Parqet-Nachbau.
- Migration der VIPER-Fachlogik nach REAPER.
- Gemeinsame universelle Agenten-Orchestrierung für REAPER und VIPER.
- Microservices, Kubernetes, Message-Broker oder neue Datenbank ohne nachgewiesenen Bedarf.
- Automatische Handelsausführung, auch nicht aus einem LLM-Ergebnis oder einem Szenario.
- Portfoliooptimierung mit algorithmisch bestimmten Zielgewichten oder ein Gesamtscore.

## Pflege

Bei Abschluss jeder Etappe: Abnahmeergebnis, tatsächlich geänderte Module, offene Punkte und README/Architektur dokumentieren. Status erst nach Prüfung auf „erledigt“ setzen.
