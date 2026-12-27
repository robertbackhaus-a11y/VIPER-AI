# Watchlist

## Zweck und fachlicher Hintergrund

Die **Watchlist** sammelt Wertpapiere, die Sie beobachten oder für einen Einstieg in Betracht ziehen, und gehaltene Werte, die Sie besonders verfolgen. Für jeden Eintrag zeigt sie die technische Bewertung der Engine (Momentum-Score, Rang), getrennt davon einen Fundamental-Score mit Komponenten und Abdeckung, die Einstufung für einen Swing-Einstieg, den Status im Einstiegsplan, Datenqualität und Nachrichtenlage. Hier legen Sie auch Strategie, Priorität und Sektor fest und nehmen neue Wertpapiere in den Datenbestand auf.

Die Watchlist ist global: Sie gilt für alle Depots. Strategien sind dagegen depotbezogen; eine in Gesamt gesetzte Strategie gilt für das Standard-Depot.

## Oberfläche

![Watchlist](../images/watchlist.png)

1. **Kopf** mit Zahl der Einträge, davon im Bestand, Stand; Filter nach Status, Strategie und Datenqualität
2. **Zur Watchlist hinzufügen**: bekanntes Wertpapier per Symbol, ISIN oder Name; erst prüfen, dann hinzufügen
3. **Neues Wertpapier aufnehmen**: ein Wertpapier, das VIPER-AI noch nicht kennt, anlegen
4. **Strategie** je Eintrag (Long-Term, Swing, ohne)
5. **Einstufung** und die weiteren Bewertungsspalten

## Schritt für Schritt

### Wertpapier hinzufügen

1. Unter **Zur Watchlist hinzufügen** Symbol, ISIN, WKN oder ID eingeben, optional eine Priorität.
2. **Prüfen**: löst das Wertpapier auf, schreibt nichts.
3. **Hinzufügen**.

### Neues Wertpapier aufnehmen

1. Unter **Neues Wertpapier aufnehmen** Art (Aktie oder ETF), Symbol und Name (Pflicht) sowie nach Möglichkeit ISIN, WKN, Börse, Währung, Land, Yahoo- und FMP-Symbol angeben; optional „nach Anlage zur Watchlist“ mit Priorität.
2. **Prüfen**: VIPER-AI prüft die Angaben, recherchiert und ergänzt nichts.
3. **Anlegen** ist nur nach einer sauberen Prüfung des unveränderten Formulars möglich.
4. Kurse lädt die nächste Marktdaten-Aufgabe; sofort geht es über die [Stammdaten](masterdata.md).

### Strategie, Priorität und Sektor setzen

1. In der Tabelle Strategie, Priorität (ganze Zahl, höher = wichtiger bei Gleichstand) und Sektor wählen.
2. **Übernehmen** speichert in der Reihenfolge Strategie, Priorität, Sektor; ein Fehler stoppt die Folge.
3. Eine Strategie erzeugt keine Order und keine Kampagne.

### Entfernen

**Entfernen** nach Bestätigung. Einstiegsgrund, These oder Notizen des Eintrags werden mit entfernt; das Wertpapier selbst und seine Transaktionen bleiben.

## Kennzahlen, Berechnung und Datenquellen

| Spalte | Bedeutung |
|---|---|
| Rang, Momentum | Momentum-Score der Engine aus Trend (Kurs über SMA50/SMA200, SMA50 über SMA200), Performance 1/3/6 Monate, RSI 14 und Drawdown 52 Wochen; je Komponente begrenzt; Summe etwa −90 bis +70; Rang absteigend nach Score |
| Fundamental | Getrennter Fundamental-Score 0–100 (siehe unten); „Daten unzureichend“ unter 60 % Abdeckung, „Nicht anwendbar“ bei ETFs |
| Widerspruch | „Momentum ohne Fundament“ (Momentum ≥ 50, Fundamental < 40) oder „Fundament ohne Momentum“ (Fundamental ≥ 60, Momentum < 20) |
| Status | Watchlist-Status (zum Beispiel Beobachtung) |
| Einstufung | Ergebnis der Swing-Freigabe: PROMOTE (freigegeben), KEEP_WATCHING (weiter beobachten), REJECT, DATA_INSUFFICIENT |
| Einstieg | Status im Einstiegsplan des [Planners](planner.md), zum Beispiel ENTRY_READY oder WAIT_FOR_TRIGGER |
| Daten | Qualität der technischen Daten: OK ab 200 Kurstagen, eingeschränkt ab 30, sonst unzureichend; veraltet nach 5 Tagen ohne Kurs |
| News | Nachrichtenlage des Market-Intelligence-Berichts: hohe Aufmerksamkeit, Aufmerksamkeit, unauffällig, nicht verfügbar |
| Bestand | Ja, wenn in einem aktiven Depot gehalten |
| Sektor | Sektor-Gruppe; „(lokal)“ = aus der lokalen Zuordnung |
| Komponenten | Punkte je Komponente: Bew(ertung), CF (Cashflow), Wachst(um), Bilanz; bei Banken und Versicherern EKR (Eigenkapitalrendite) statt CF und ohne Bilanz |
| Abdeckung | Anteil der gewichteten Kennzahlen, die vorliegen |
| Fund.-Stand | Periodenende der letzten zwölf Monate (TTM), auf denen der Fundamental-Score beruht |
| Hinweise | Zahl der Hinweise; die Erklärung steht im Tooltip (zum Beispiel Basiseffekt, Verlust, veraltete Bewertungszeile) |

### Fundamental-Score

Der Fundamental-Score ist eine eigene Perspektive neben dem Momentum-Score. Er ändert weder Momentum-Score noch Rang, Einstufung, Einstieg oder Planner, und beide Scores werden nie zu einem Gesamtscore verrechnet. Er hat nichts mit der Spalte „Daten“ oder der Datenqualität der Swing-Freigabe zu tun.

| Komponente | Gewicht | Kennzahlen |
|---|---|---|
| Bewertung | 35 | KGV und EV/EBITDA; relativ zum Median der Sektor-Gruppe, wenn mindestens 5 Werte der Gruppe vorliegen, sonst absolute Bänder (KGV 10 bis 35, EV/EBITDA 6 bis 25) |
| Cashflow | 25 | FCF-Rendite (8 % und mehr volle Punkte, 0 % und weniger keine) und FCF im Verhältnis zum Gewinn (1,0 volle Punkte, 0,5 keine) |
| Wachstum | 25 | Umsatz und Gewinn der letzten zwölf Monate gegen die zwölf Monate ein Jahr zuvor; je Rate auf −30 % bis +30 % begrenzt, der Rohwert bleibt sichtbar |
| Bilanz | 15 | Nettoverschuldung zu EBITDA (0 oder Nettofinanzposition volle Punkte, 4 und mehr keine) |

Regeln:

- **Fehlende Werte zählen nie als null.** Die Gewichte der vorhandenen Kennzahlen werden normiert; unter 60 % Abdeckung gibt es keinen Score.
- **Ein Verlust ist nie günstig:** negatives KGV oder negatives EBITDA ergeben 0 Punkte.
- **Basiseffekt:** über +100 % Wachstum oder bei einem Vorjahresgewinn unter 1 % des Vorjahresumsatzes erscheint der Hinweis BASE_EFFECT. War der Vorjahresgewinn null oder negativ, wird keine Rate berechnet.
- **Banken und Versicherer** (geprüfte Liste in `financial_models_v1.json` oder Branche Bank/Versicherung) werden mit KGV, KBV (1 bis 3), Eigenkapitalrendite (15 % volle Punkte, 5 % keine) und Wachstum bewertet; FCF, EV/EBITDA und Nettoverschuldung entfallen. Börsenbetreiber und Zahlungsdienstleister bleiben im Standardmodell.
- **Bekannte Sondereffekte** (Einmalzahlungen, Zusatzwoche) aus `fundamental_special_items_v1.json` werden gekennzeichnet, nicht herausgerechnet.
- **Alle Gewichte, Bänder und Schwellen sind ungetestete Startannahmen.** Sie sind nicht durch einen Backtest belegt und zentral in `strategy_config.FundamentalScoreConfig` festgelegt.

Quellen: Kurse (Yahoo), Engine-Bewertung, Market-Intelligence-Bericht (Aufgabe Market Intelligence), Candidate Discovery (Aufgabe Candidate Discovery), Sektorkarte.

## Ergebnisse richtig lesen

- **Ein hoher Score ist kein Kaufsignal.** Erst wenn die Einstufung PROMOTE ist und der Planner ENTRY_READY meldet, plant VIPER-AI einen Einstieg ein, und auch dann nur als Simulation.
- **Score unter 20:** WAIT_FOR_TRIGGER; ein Swing-Einstieg wird nicht geplant.
- **„News-Bericht fehlt“:** Der Market-Intelligence-Bericht ist nicht vorhanden oder älter als 24 Stunden.
- **Leere Score-Zelle:** Für die Berechnung fehlen Daten; der Eintrag wird ans Ende sortiert, nicht entfernt.
- **Fundamental-Score ist keine Kaufempfehlung.** Ein Widerspruch ist ein Hinweis zum Nachsehen, keine Entscheidung; die Sortierung nach der Spalte ändert keinen Rang.
- **„Daten unzureichend“ beim Fundamental-Score:** meist fehlt die Aktienzahl (dann fehlen KGV und FCF-Rendite) oder die Bewertungszeile ist älter als die gespeicherten Fundamentaldaten (Hinweis „Bewertungszeile älter …“; die nächste Aufgabe Bewertungskennzahlen aktualisiert sie).

## Beispiel

Voltchip Semiconductor (VCHP) steht mit Score 60,5 auf Rang 1, Status Beobachtung, Daten OK, im Bestand. Da VCHP bereits gehalten wird, plant der Planner keinen Neueinstieg (BLOCKED_EXISTING_POSITION); die Swing-Regeln (Gewinnziele, Nachkauf) gelten für die bestehende Position. Kupferberg Minen (KBM) hat Score −8,4: negativer Trend, kein Nachkauf.

## Zusammenspiel mit anderen Funktionen

- Einstiegsplanung: [Planner](planner.md).
- Stammdaten, Symbole, Kurshistorie: [Stammdaten](masterdata.md).
- Sektorzuordnung und Konzentration: [Sektoren](sectors.md).
- Vertiefte Analyse: [Intelligence](intelligence.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Prüfen findet das Wertpapier nicht | Nicht im Datenbestand | **Neues Wertpapier aufnehmen** |
| „Anlegen“ bleibt gesperrt | Prüfung nicht sauber oder Formular geändert | Fehler beheben, erneut prüfen |
| Daten „unzureichend“ | Weniger als 30 Kurstage | Historie abrufen ([Stammdaten](masterdata.md)) |
| Sektor fehlt | Symbol nicht in der Sektorkarte | Sektor in der Tabelle wählen (lokale Zuordnung) |
| Strategie-Änderung ohne Wirkung im Depot | In Gesamt gesetzt (gilt für das Standard-Depot) | Im gewünschten Depot setzen |
| Fundamental „Daten unzureichend“ | Aktienzahl, Fundamentaldaten oder Vorjahresbasis fehlen | Datenlücken in den [Stammdaten](masterdata.md) prüfen; nichts wird geschätzt |
| Bewertung immer „absolut“ | Weniger als 5 Werte der Sektor-Gruppe mit KGV bzw. EV/EBITDA | Hinweis beachten; mehr Werte der Gruppe in den Datenbestand aufnehmen |
