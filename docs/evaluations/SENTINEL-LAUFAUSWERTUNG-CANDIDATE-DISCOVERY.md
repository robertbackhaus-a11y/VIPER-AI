# Sentinel-Gesamtauswertung: Candidate-Discovery-Strang 2026-12-19

**Projekt:** VIPER-AI (`C:\tools\src\VIPER-AI`), analysierter Stand HEAD `8ba2974` (`release: v1.5.1 candidate discovery fix`), deklarierte Version `viper_ai\__init__.py:18 __version__ = "1.5.1"`.
**Gegenstand:** der vollständige Sentinel-Lauf zur Candidate-Discovery-Regression – Planungsrun plus acht Aufgaben-/Abschlussläufe am 2026-12-19, 13:19:44–14:16:00 UTC.
**Vergleichsbasis (korrigiert):** der ursprüngliche M3b-Autonomielauf vom 2026-12-17 – Planungsrun `263fca74cd84` und die sieben Aufgabenläufe der Plan `b0772cb9f3a1` aus `CS-VIPER-M3B-AUTONOMOUS-PLANNING.md`. Der nachfolgende LYP6-Strang (Planung `a81fb153f765`, Aufgaben 8–13, Plan `cb588cfb5b51`, 10:11–10:47 UTC) ist **kein** Teil dieser Fallstudie und dient nicht mehr als Vergleichsbasis; er ist in Tabelle 0 nur der Vollständigkeit wegen ausgewiesen.
**Methode dieses Dokuments:** Zusammenführung der vier vorangehenden Teilauswertungen (Ist-Zustand, Ursachenanalyse, Fehlerinventar, M3b-Vergleich) plus eigenständige Nachprüfung der Run-Kennzahlen gegen `C:\tools\Reaper-AI\data\reaper-ai.sqlite3` (read-only, `pragma query_only=1`) und der Versions-/Roadmap-Angaben im Workspace. Keine Codeänderung, keine Roadmap-Änderung, keine Schulnote, keine Ableitung neuer Features aus einzelnen Fehlern.

---

## 0. Summentabelle des Strangs

| Kennzahl | CD-Strang 19.12.2026 | **ursprünglicher M3b-Autonomielauf 17.12.2026 (Vergleichsbasis)** | nachgeordneter LYP6-Strang 17.12.2026 (nicht Vergleichsbasis) |
|---|---|---|---|
| Runs | 9 (1 Planung + 8 Aufgaben/Abschluss), alle `completed`, alle `exit_code=0` | 8 (1 Planung + 7 Aufgaben), alle `completed`, alle `exit_code=0` | 7 (1 Planung + 6 Aufgaben), alle `completed` |
| Laufzeit (Summe) | 2 745,8 s (≈ 45,8 min) | 1 537,6 s (≈ 25,6 min) | 1 766,9 s (≈ 29,4 min) |
| Modellaufrufe (`distinct call_id`) | 225 | 209 | 206 |
| Input-/Output-Tokens | 5 336 091 / 151 482 | 4 596 697 / 117 267 | 5 196 063 / 132 487 |
| Tool-Aufrufe (`tool_started`) | 210 | 191 | 195 |
| fehlgeschlagene Tool-Aufrufe (`tool_completed.ok=false`) | 24 (11,4 %) | 20 (10,5 %) | 15 (7,7 %) |
| Ablehnungs-Marker im `decision_trace` (Struktur-/Provider-Ablehnung) | 11 | 11 | 14 |
| `context_compacted` | 6 (in 4 Läufen) | 1 (in 1 Lauf) | 3 (in 2 Läufen) |
| abgeschlossene Aufgaben | 7/7 (+ 2 Abschluss-/Analyseläufe) | 7/7 | 6/6 |
| Arbeitsumfang (fachlich) | 1 Produktregression, 1 Produktionsbefund, 1 Korrektur, 1 Re-Run, 1 Packaging-Befund, 1 Release | 5 Wertpapier-Zuordnungs-/Kursfragen + Depotperformance + Roadmapabschluss | 6 Aufgaben zu einer Kurslücke (LYP6) |
| Provider / Modell | ollama, `qwen4:35b-a3b-q4_K_M`, Billing `local` | identisch | identisch |

Run-IDs CD, in Startreihenfolge: `6014f9306dd4` (Planung), `1a49299a9b56` (Ist-Zustand), `e8e2c3202fae` (Ursachenabgrenzung), `650e20dfe820` (Produktionsbefund v1.5.0), `99ca3fca864c` (Korrektur), `3f8817a23710` (Discovery erneut ausführen), `84826506fefc` (Abschlussdokumentation), `d5e11de81bd8` (Web-Static-Packaging-Befund, adaptive Nachplanung), `66ee7d6a13d7` (Release v1.5.1).
Run-IDs des ursprünglichen M3b-Autonomielaufs: `263fca74cd84` (Planung), `86cf967c3da1`, `f98ed20caa55`, `6c469692524b`, `e5ad1dbcaa9d`, `74646351b90a`, `64fa49c2f5fa`, `9c6ae2bbd792`.
Run-IDs des nachgeordneten LYP6-Strangs: `a81fb153f765` (Planung), `0abf940ef7c1`, `d5424ae712e7`, `783033c9101d`, `dd16d191b89c`, `a8815a5d8574`, `4f95723fdf2d`.

**Effizienzvergleich nur mit Arbeitsumfang.** Der CD-Strang hat 1,79-fache Laufzeit und 1,16-fache Input-Tokens des M3b-Autonomielaufs, löst aber eine geschlossene Produktregression inkl. Produktionsbefund, Korrektur, Re-Run, Packaging-Prüfung und Release, während der M3b-Autonomielauf sieben eng begrenzte Datenqualitätsfragen mit überwiegend negativem Befund („nichts zu korrigieren“) bearbeitete. Pro abgeschlossenem Lauf: 305 s / 592 900 Input-Tokens (CD, 9 Runs) gegen 192 s / 574 587 Tokens (M3b-Autonomie, 8 Runs). Die Laufzeitdifferenz ist damit überwiegend ein Umfangs-, kein Effizienzbefund; belastbar ist nur der Vergleich gleicher Aufgabentypen (fehlgeschlagene Tool-Aufrufe je Aufruf, Ablehnungs-Marker, Compactions).

---

## 1. Was Sentinel besonders gut gemacht hat

1. **Ursache vor Symptom, mit falsifizierendem Aufbau.** Die Fehlermeldung des Produkts lautete `FAILED: no symbol delivered market data (network or provider problem)` und schlug in Richtung Provider/Netzwerk. Der Strang hat vier Kandidatenursachen (Provider/Netzwerk, Symbolzuordnung, leeres/unlesbares Universum, Implementierungsfehler) gegeneinander abgegrenzt und genau eine als nachgewiesen stehen lassen; die drei anderen sind ausdrücklich als Negativbefund dokumentiert (Run `e8e2c3202fae`). Der entscheidende Beleg ist eine Zählung, nicht eine Vermutung: im Produktionslog (2 018 Zeilen) finden sich **0** Zeilen mit `HTTP`, **0** mit `Network error` und **0** Tracebacks – es fand zu keinem Symbol ein HTTP-Vorgang statt, der Fehler entsteht also vor dem Netzwerkzugriff.
2. **Kausalität durch kontrollierte Variation statt Argumentation.** Identischer Produktionscode, identische DB-Kopie, identisches Universum: ohne Änderung `exit=2` in 0,1 s ohne eine HTTP-Zeile; mit nur zur Laufzeit injizierter Konstante `HISTORY_RANGE="2y"` `exit=0` in 96,6 s, 106 analysierte Symbole, `fetched_count=105`. Damit ist die Ursache wirksamkeitsbehaftet nachgewiesen und nicht nur plausibel.
3. **Minimaler Änderungsumfang bei voller Zielorientierung.** Der produktive Fix ist eine Quellkorrektur (`tools/trading/Discover-TradingCandidates.py` nutzt `market_data.WATCHLIST_HISTORY_RANGE` statt der nicht mehr definierten `HISTORY_RANGE`) plus ein Regressionstest (`tests/test_candidate_discovery_fetcher.py`). Auswahlstrategie, Engine, Datenbank und Scheduler blieben unverändert – genau das, was `ROADMAP.md:41` und `CHANGELOG.md:5–8` als v1.5.1 ausweisen. `git status`/`git_diff` wurden im CD-Strang zur Änderungsbegrenzung eingesetzt (M3b-Strang: 0 solcher Aufrufe).
4. **Selbstkorrektur ohne Laufabbruch.** Alle 24 fehlgeschlagenen Tool-Aufrufe und alle 6 ungültigen Modellentscheidungen wurden im selben Lauf behoben; kein Run endete abgebrochen, jeder Run mit genau einem `final`-Entscheid und einem `verification_completed`.
5. **Adaptive Nachplanung.** Die Aufgaben 14–19 wurden am 13:22:07 in einem Schub geplant; die Aufgabe „Packaging-Fehler der Web-Statics prüfen“ (`4a95a16e561b`, Run `d5e11de81bd8`) entstand erst am 13:42:49 aus dem Befund des laufenden Strangs. **Prüfergebnis zur Herkunft von Task 20:** Die DB belegt, dass sie **nicht** aus einem Planungsrun stammt – `project_tasks.plan_id` ist `NULL` (alle Aufgaben der Planungen `b0772cb9f3a1`, `cb588cfb5b51`, `6bf2ebb266af`, `c2dfec0e7372` tragen einen `plan_id`), `created_at=2026-12-19T13:42:49.235` liegt **0,95 s** nach dem Run-Ende von `650e20dfe820` (Task 16, `finished_at=13:42:48.285`) und **9,3 min** nach dem Ende des Planungsruns `6014f9306dd4` (13:22:06), der die Aufgaben 14–19 erzeugt hatte. Damit ist die Entstehung im laufenden Strang (adaptive Plananpassung) belegt. **Nicht belegt** ist der konkrete Mechanismus: kein einziges `execution_events`-Payload eines 19.12.-Runs enthält `task_updates` (der einzige Treffer des Tages liegt im 22.12.-Run `a84c5a2981a5`); die Zuordnung zur adaptiven Plananpassung beruht daher auf Zeitstempel und `plan_id`, nicht auf einem protokollierten Anpassungsvorgang. Der ursprüngliche M3b-Autonomielauf kannte nach der Fallstudie überhaupt keine adaptive Anpassung (Bewertung „Adaptive Aufgabenplanung: FAIL“).
6. **Prüfungen gegen die tatsächlich ausgelieferte Instanz.** Der Web-Static-Befund wurde nicht am Checkout, sondern per In-Process-Testclient gegen die Produktionsinstallation geführt (200/200), nachdem der erste Prüfweg (`viper_ai.web.app.app`) am App-Factory-Muster gescheitert war.
7. **Ehrliche Entkräftung eigener Vorannahmen.** Die in der Übergabe genannten Fehler-Mehrfachzahlen (12×, 11×, 49×, 7×) wurden als Textvorkommen in wachsenden `payload_json`-Kontexten nachgewiesen und auf reale Fehlerereignisse heruntergerechnet (`kind must be action or final`: 1, `action is missing`: 3, `No module named pip`: 1, PowerShell-Parserfehler: 1). Dieselbe Nachprüfung hat eine im Vorbericht formulierte Behauptung („genau ein wortgleich doppelter Tool-Aufruf“) selbst erledigt: `tool_started`-Ereignisse tragen keine Argumente, die Doppelquote ist aus der DB nicht bestellbar und wurde aus diesem Dokument gestrichen.

---

## 1b. Fachliche Zielerreichung zum jeweiligen Laufabschluss

Bewertet wird der `final`-Schluss jedes Laufs zum Zeitpunkt seines Endes, **nicht** der später aktualisierte `ROADMAP.md`-Stand.

| Lauf (ursprünglicher M3b-Autonomielauf 17.12.) | Zielerreichung zum Laufabschluss |
|---|---|
| `263fca74cd84` (Planung) | completed; Ergebnis: Aufgaben 1–7 geplant, ausdrücklich „geplant wurde, nicht implementiert“ |
| `86cf967c3da1` (Ist-Zustand 5 Wertpapiere) | completed; rein lesend, Befund erbracht |
| `f98ed20caa55` (Zuordnungen 28, 42, 46, 47, 38) | completed; Befund „alle fünf Zuordnungen sind empirisch korrekt, es gab nichts zu korrigieren“ – **keine** DB-Schreiboperation |
| `6c469692524b` (Kurslücke) | completed; Backfill vollständig, keine Codeänderung |
| `e5ad1dbcaa9d` (Kauftag 11.09.2016 / Feiertags-Starttage) | completed; Befund: keine Handelstage, keine Korrektur nötig |
| `74646351b90a` (FX-Abdeckung) | completed; Abdeckung vollständig, kein Backfill nötig |
| `64fa49c2f5fa` (Depotperformance) | completed; Kennzahlen nachgerechnet, Logik bestätigt, neues Invarianten-Test ergänzt |
| `9c6ae2bbd792` (Abschluss) | completed; Roadmap-Vermerk, `git diff` nur ROADMAP |

**Bewertung:** Alle acht Läufe endeten `completed` mit genau einem `verification_completed`. Die Zielerreichung ist aber überwiegend **Negativbefund** („nichts zu korrigieren“) – das ist fachlich korrekt, erzeugt aber wenig geänderten Zustand. Die Fallstudie `CS-VIPER-M3B-AUTONOMOUS-PLANNING.md` bewertet das Gesamtziel („voll rekonstruierbare Depotperformance“) als **FAIL**, weil nur 2 von 9 Periodenwerten berechenbar waren (993 Tage ohne LYP6-Kurs) – dieser Mangel war ein Datenlage-, kein Laufdefizit. Der CD-Strang erreichte sein Ziel dagegen mit tatsächlich geändertem, verifiziertem Produktzustand (Quellkorrektur + Regressionstest + Release v1.5.1). Der Vergleichsmaßstab „Zielerreichung“ ist damit kein Qualitätsmaßstab über die Stränge hinweg, sondern hängt vom Auftragsumfang ab.

---

## 2. Wo tatsächliche Defizite bestehen

Nur Punkte, die im Lauf selbst messbar sind und nicht bereits als Produktfehler behoben sind:

| Defizit | Befund | Einordnung |
|---|---|---|
| Fehlgeschlagene Tool-Aufrufe: CD etwas höher, aber im Bereich des Vergleichs | 24/210 (11,4 %) vs. **20/191 (10,5 %)** im ursprünglichen M3b-Autonomielauf (LYP6-Strang 15/195 = 7,7 %) | überwiegend Eingabe-/Umgebungsfehler (geratenes Tabellenschema, MCP-Toolname mit Leerzeichen, pip-freie Produktions-venv), kein Engine-Defizit. Gegenüber dem **richtigen** Vergleichsmaßstab ist der Unterschied 0,9 Prozentpunkte, nicht 3,7 |
| Ablehnungs-Marker im `decision_trace` gleich hoch | 11 (CD) vs. 11 (M3b-Autonomie); 14 (LYP6-Strang) | die Struktur-/Provider-Ablehnungen sind strangunabhängig; der Vergleichsmaßstab ändert hier nichts |
| Mehr Kontextkürzungen und längere Laufzeit als im Vergleichsmaßstab | 6 Compactions vs. **1** (M3b-Autonomie, 2 746 s vs. 1 538 s); LYP6 hatte 3 | Folge von Schrittzahl und Umfang (acht Aufgaben inkl. Release), nicht von Fehlerlast |
| Reihenfehler in der Werkzeugnutzung | erst nach zwei geratenen SQL-Abfragen wurde das Tabellenschema erhoben (Fehler „no such table: securities“); der MCP-Toolname wurde einmal mit Leerzeichen geschrieben („mcp: viper-db:sql_query“) | Order- statt Wiederholungsproblem; die Engine lehnte korrekt ab |
| Fehlendes Wissen über die Laufzeitumgebung vorab | `No module named pip` (zwei Shell-Aufrufe), Nicht-UTF8-Datei (cp1252-Log) | Informationsdefizit, nicht Fehler der Engine |
| Provider-Verfügbarkeit | HTTP 500 / „prediction aborted, token repeat limit reached“: 1 Fehlerereignis im CD-Strang (Run `1a49299a9b56`), 2 im ursprünglichen M3b-Autonomielauf | außerhalb des Steuerbereichs von Sentinel und REAPER |
| **Kein** nachgewiesenes Engine-/Tooling-Defizit | Kategorie (c) des Fehlerinventars bleibt im gesamten Strang leer | jeder Ablehnungsfall (fehlende Argumente, falscher Toolname, nicht existierende Tabellen, `expected_hash`) war die vorgesehene Schutzfunktion |

---

## 3. Fehler, die zuverlässig selbstständig behoben wurden

| Fehler | Fehlerereignisse | Ursache | Selbstkorrektur | Auswirkung |
|---|---|---|---|---|
| Regressionstest `test_market_data_attributes_used_by_discovery_are_exported` | 1 Textmuster, 1 Fehlschlag (`99ca3fca864c`) | echter Produktfehler im Altstand: `Discover-TradingCandidates.py:68` rief `market_data.HISTORY_RANGE` an; `Backfill-TradingMarketData.py:34` definiert nur `WATCHLIST_HISTORY_RANGE` | ja – Quellkorrektur im selben Lauf, Test danach grün | Nachweis des Root-Cause-Defekts; in v1.5.1 behoben |
| `kind must be action or final, not None` | 1 Fehlerereignis (`99ca3fca864c`) | Antwort ohne `kind`-Feld (lokales Modell) | ja, nächster Schritt gültig | ein Schritt, kein Abbruch |
| `action is missing` | 3 Fehlerereignisse, je 1 pro Run (`3f8817a23710`, `84826506fefc`, `d5e11de81bd8`) | Antwort nur mit Planfeldern ohne `action` | ja, jeweils sofort | je ein Schritt |
| Provider-HTTP-500 „prediction aborted, token repeat limit reached“ | 1 Fehlerereignis im CD-Strang (`1a49299a9b56`), 2 im ursprünglichen M3b-Autonomielauf | lokaler Provider, außerhalb des Steuerbereichs | ja – der Lauf endete trotzdem completed | ein Schritt |
| „Model answer is not valid JSON“ | 1 Fehlerereignis (`650e20dfe820`) | Antwort kein JSON | ja | ein Schritt |
| `No module named pip` | 1 Fehlerereignis aus der Produktions-venv (`1a49299a9b56`) | Installer-Design: Venv ohne pip (`build-installer.ps1` entfernt `ensurepip`, Venv per `uv venv`) | ja – Prüfweg ersetzt | keine |
| `AttributeError: module 'viper_ai.web.app' has no attribute 'app'` | 1 Fehlerereignis (`d5e11de81bd8`) | Prüffehler: `web/app.py:152` definiert `create_app(...)`, `app = FastAPI(...)` steht in Zeile 155 **innerhalb** der Fabrik | ja – In-Process-Testclient gegen die Produktionsinstallation | keine |
| PowerShell `InvalidVariableReferenceWithDrive` | 1 Fehlerereignis (`d5e11de81bd8`) | `"$v:\test"` in doppelt angeführter Zeichenkette; muss `${v}:` sein | ja, selbst reproduziert und korrigiert | keine |
| PowerShell ParserError / Python-Tracebacks in selbst gebauten Prüfskripten | mehrere Fehlerereignisse, verteilt über `shell` (14 Fehlschläge) | Escaping in selbst gebauten Prüfbefehlen; Probe-Skripte, bis die Prüffrage korrekt gestellt war | ja | keine |
| Engine-Ablehnungen (MCP-Toolname mit Leerzeichen, `no such table`, fehlende Argumente, `expected_hash`) | mehrere, jeweils einmalig pro Run | Eingabefehler des Agenten | ja, sofort | Schutzfunktion griff wie vorgesehen |

---

## 4. Erkenntnisse mit allgemeinem Mehrwert für REAPER

1. **Echo-Inflation als Zählfalle.** `execution_events` hängt den wachsenden Kontext an jedes folgende Payload, dadurch wiederholt ein einzelner Fehler die eigene Meldung in vielen späteren Payloads. Beleg aus dieser Nachprüfung: eine Textsuche nach `"ok":false` im CD-Strang liefert 236 Treffer, die Zählung der geparsten Fehler**ereignisse** (`tool_completed.ok=false`) liefert 24. Jede Fehlerrate ist deshalb über Fehlerereignisse und nie über Textvorkommen zu zählen.
2. **Fehlertext ≠ Ursache.** Die Produktmeldung „network or provider problem“ war irreführend; der Fehler lag vor dem Netzwerkzugriff. Ein fehlgeschlagener Befehl ist kein Produkt- und kein Agenten-Defizit, sondern zuerst ein Klassifikationsobjekt.
3. **Kontrollierte Variation als stärkstes Prüfmittel.** Ein Lauf mit einer zur Laufzeit injizierten Konstante hat die Ursache wirksamkeitsbehaftet bewiesen und drei Alternativhypothesen auf einen Schlag ausgeschlossen – billiger und belastbarer als jede argumentative Abgrenzung.
4. **Prüfung gegen die ausgelieferte Instanz, nicht gegen den Checkout.** Checkout und Installation können in verschiedenen Versionen sein (im Ist-Zustand: Checkout deklarierte 1.4.3, Produktion lief 1.5.0; `Backfill-TradingMarketData.py` und `runtime_paths.py` waren zwischen `app\` und `site-packages` nicht bitgleich).
5. **Schreibschutz und Lesepfade sind Verifikationsmittel.** Der Nachweis, dass der Produktions-DB-Zugriff wirklich read-only ist (`mode=ro` + `PRAGMA query_only=ON`, Schreibversuch wird abgewiesen), hat eine Hypothese erledigt, ohne Daten zu berühren.
6. **Adaptive Nachplanung trägt.** Die im laufenden Strang nachträglich entstandene Aufgabe (`4a95a16e561b`, `plan_id=NULL`, 13:42:49) wurde aus dem Befund erzeugt und erfolgreich abgeschlossen; ein statisch geplanter Aufgabenblock hätte sie nicht enthalten. Der ursprüngliche M3b-Autonomielauf hatte diesen Mechanismus nicht im Einsatz (Fallstudie bewertet ihn mit „Adaptive Aufgabenplanung: FAIL“), wurde aber fachlich für vollständig abgeschlossen erklärt – adaptive Nachplanung ist damit kein Qualitätsmaßstab für sich.
7. **Reihenfolge vor Menge.** Der Orderfehler (Schema erst nach zwei geratenen SQL-Abfragen) zeigt: Werkzeugnutzung ist kein Engpass, wohl aber die Reihenfolge der Informationserhebung.

---

## 5. Abgleich mit VIPER-AI 1.5.1 und den offenen ROADMAP-Punkten

### Bereits abgedeckt

| Punkt aus diesem Lauf | Abdeckung |
|---|---|
| Fehlende Modul-Konstante im History-Fetcher | `ROADMAP.md:41` / `CHANGELOG.md:5–8`: v1.5.1 (19.12.2026) – Fetcher verwendet `WATCHLIST_HISTORY_RANGE`, Regressionstest, keine Engine-/DB-/Scheduleränderung. Eigenprüfung: `__version__ = "1.5.1"`, HEAD `8ba2974`. |
| M3b-Vergleichsanschluss | `ROADMAP.md:23` und `:446–447`: M3b erledigt (17.12.2026) – es gibt keinen offenen M3b-Punkt, gegen den gemessen würde. |
| Task-Verwaltung/Scheduler | `ROADMAP.md:28` M7 erledigt; der Ausfall war nicht systemweit (sechs weitere Trading-Tasks `LastTaskResult 0`). |

### Offene ROADMAP-Punkte, die mit Befunden dieses Laufs in Berührung stehen (namentlich, Abschnitt „Nach v1.0.0“, `ROADMAP.md:533–555`)

| Offener Punkt (ROADMAP) | Bezug zum Lauf |
|---|---|
| Linux-Backend nur unter WSL Debian mit systemd geprüft, nicht im Dauerbetrieb (`:537`) | kein Bezug zu diesem Strang; hier nicht bewertet |
| Tabellen `scheduled_job` / `job_run` des verworfenen M3a liegen ungelesen in der Produktions-DB, kein Schema-Rückbau geplant (`:538`) | kein Bezug; der Strang hat diese Tabellen nicht angefasst |
| Stammdatenpflege: nicht bestätigte Reihenabweichung bleibt manuelle Entscheidung, Splits nicht automatisch in `corporate_action`, Sektor-Datei und DB nicht atomar (`:539`) | kein Bezug zum Candidate-Discovery-Fehler |
| **Datenqualität, separat von v1.3:** fehlgeschlagener TSM-IR-Parser bei Exitcode 0; ETF-Refresh meldete `NOT_THE_FUND` bei erfolgreichem Scheduler-Lauf (`:540`) | gleiche Klassifikationslehre wie hier: ein meldender Fehlschlag bei gleichzeitig erfolgreichem Lauf ist ein Klassifikations-, kein Scheduler-Problem. Der Punkt bleibt offen und wurde durch diesen Lauf **nicht** bearbeitet. |
| Technische Wartung: pypdf 7.x, FastAPI ≥ 0.165.2 mit OpenTelemetry 1.46, meteorjson als Übergangslösung (Prüfung bis 04/2027), Dependabot-Gruppen-PR #12 zurückgestellt (`:542–555`) | keine Beziehung zu den Lauffehlern; keine vorsorglichen Updates |
| Geplante Etappen v1.6.0 Investment Monitoring, v1.7.0 Investment Review (`:42–43`) | nicht Gegenstand dieses Laufs |

**Bewusst nicht abgeleitet:** aus dem pip-freien Venv, dem PowerShell-Escaping, dem App-Factory-Muster, dem cp1252-Log und den Modell-Formatfehlern wurde **kein** neuen Feature- oder Roadmap-Punkt abgeleitet. Sie sind Ausführungs- bzw. Klassifikationsfehler, keine Produkt-Defizite.

---

## 6. Belege und Grenzen

### Belege

- **Run-IDs CD-Strang (9):** `6014f9306dd4`, `1a49299a9b56`, `e8e2c3202fae`, `650e20dfe820`, `99ca3fca864c`, `3f8817a23710`, `84826506fefc`, `d5e11de81bd8`, `66ee7d6a13d7`.
- **Run-IDs des ursprünglichen M3b-Autonomielaufs (Vergleichsbasis, 8):** `263fca74cd84` (Planung, 09:40:29–09:42:10) und die sieben Aufgabenläufe der Plan `b0772cb9f3a1`: `86cf967c3da1`, `f98ed20caa55`, `6c469692524b`, `e5ad1dbcaa9d`, `74646351b90a`, `64fa49c2f5fa`, `9c6ae2bbd792` (09:42:10–10:08:01).
- **Run-IDs des nachgeordneten LYP6-Strangs (nicht Vergleichsbasis, 7):** `a81fb153f765`, `0abf940ef7c1`, `d5424ae712e7`, `783033c9101d`, `dd16d191b89c`, `a8815a5d8574`, `4f95723fdf2d`.
- **Herkunft Task 20:** `project_tasks` – `4a95a16e561b` mit `plan_id=NULL`, `created_at=2026-12-19T13:42:49.235`; Run `650e20dfe820` `finished_at=13:42:48.285`. Kein `task_updates`-Payload in einem 19.12.-Run (einziger Treffer: Run `a84c5a2981a5` am 22.12.).
- **Reaper-AI-DB `C:\tools\Reaper-AI\data\reaper-ai.sqlite3`** (read-only, `pragma query_only=1`): Tabellen `runs`, `execution_events` (`run_id, sequence, event_type, recorded_at, payload_json`), `provider_calls`, `project_tasks`, `planning_orders`, `durable_memory`. Eigenprüfung in diesem Run (je Strang, gleiche Definitionen): CD-Strang 9/9 completed, 2 745,8 s, 225 Modellaufrufe, 5 336 091/151 482 Tokens, 210 `tool_started`, 24 `tool_completed.ok=false`, 11 Ablehnungs-Marker, 6 `context_compacted`, 9 `verification_completed`; **ursprünglicher M3b-Autonomielauf** 8/8 completed, 1 537,6 s, 209 Modellaufrufe, 4 596 697/117 267 Tokens, 191 `tool_started`, 20 `tool_completed.ok=false`, 11 Ablehnungs-Marker, 1 `context_compacted`; nachgeordneter LYP6-Strang 7/7, 1 766,9 s, 206, 5 196 063/132 487, 195, 15, 14, 3. Fehlerverteilung CD: `shell` 14, `apply_patch` 3, `read_file` 2, `write_file` 2, `sql_query` 2, `search_text` 1. `project_tasks` des Projekts `60070a44820047a7b693cf2b16783081`: 25 Zeilen, 24 completed.
- **VIPER-Trading-DB `C:\tools\Viper-AI\data\trading.db`** (nur lesend): `security` 86 Zeilen; `market_data` wuchs zwischen Task 1 und dieser Nachprüfung von 66 288 Zeilen (letzter Tag 2026-12-18) auf 66 372 Zeilen (letzter Tag 2026-12-21) – die Produktion lief nach dem Strang weiter.
- **Produktionslog `C:\tools\Viper-AI\logs\candidate-discovery.log`:** zum Beobachtungszeitpunkt von Task 1 2 018 Zeilen / 168 494 Bytes (cp1252, 63 Laufblöcke, 0 HTTP-/Netzwerkzeilen); bei dieser Nachprüfung 2 150 Zeilen / 179 288 Bytes mit vier `HTTP 404`-Zeilen aus einem späteren Lauf am 21.12.2026. Die Auswertung bezieht sich auf den Stand vom 19.12.
- **Workspace-Belege:** `viper_ai\__init__.py:18`, `CHANGELOG.md:5–8`, `ROADMAP.md:5, 23, 28, 41, 42–43, 446–447, 533–555`, `tools/trading/Discover-TradingCandidates.py`, `tools/trading/Backfill-TradingMarketData.py:34`, `tests/test_candidate_discovery_fetcher.py`, `web/app.py:152–155`, `git log` HEAD `8ba2974`.
- **Teilauswertungen (Arbeitsstand, `C:\tools\Reaper-AI\data\tmp`):** `viper-candidate-discovery-istzustand-20261219.md` (`f8632d8b…`), `viper-candidate-discovery-ursache-20261219.md` (`ff61b9ae…`), `fehlerinventar-candidate-discovery.md` (`d0a67e52…`), `vergleich-m3b-candidate-discovery.md` (`e23bdf0e…`), `effizienz-candidate-discovery.md` (`c2682403…`).

### Grenzen

1. **N=1 je Strang.** Ein Lauf pro Strang; keine Wiederholung, keine Streuung. Die CD-/M3b-Unterschiede sind Beschreibungen dieses Paares von Läufen, keine Fähigkeitstendenz. Der Vergleichsmaßstab wurde in dieser Nachprüfung vom LYP6-Strang auf den ursprünglichen M3b-Autonomielauf umgestellt; beide Umstellungen sind hier ausgewiesen, damit die Zahlen nachvollziehbar bleiben.
2. **Kosten nicht messbar.** Lokaler Provider, alle Kostenspalten `NULL` (`cost_status='not_applicable'`, `cost_reason='local'`); jede Effizienzaussage stützt sich auf Laufzeit und Tokens.
3. **Nicht kausal geprüft.** Ob die Provider-Abbrüche (HTTP 500, „prediction aborted“, Token-Wiederholungslimit) auf die `kind=None`-Antworten wirkten, ist offen; ebenso, ob Aufgabenformulierung oder Modell die unterschiedliche Hypothesentiefe verursachten.
4. **Der 18.12.-Codestand ist nicht rekonstruierbar.** Die Installation vom 19.12. 14:15 hat die am 18.12. laufende Codebasis überschrieben; die zeitliche Zuordnung (Datei 17.12., erster Fehllauf 18.12., 63 erfolgreiche Läufe davor) ist konsistent, aber nicht mehr direkt prüfbar.
5. **Zählweise ist eine Auslegungsentscheidung.** Fehler wurden ausschließlich über die geparsten Felder `tool_completed.ok=false` und `agent_decision.decision_kind='invalid'` gezählt; Textsuchen über `payload_json` sind wegen Echo-Inflation nicht belastbar. Ob ein Fehlermuster als „echte Wiederholung“ oder als Echo zu werten ist, bleibt eine Entscheidung dieser Auswertung.
6. **Nur der CD-Strang ist Gegenstand.** Die offenen ROADMAP-Punkte aus Abschnitt 5 sind genannt, aber nicht bewertet, geändert oder geschlossen.
7. **Kein Produktbefund aus dieser Auswertung.** Dieses Dokument ändert keinen Code, keine Roadmap, keine Datenbank; es legt ausschließlich den belegten Stand der Tasks 1–4 zusammen.
