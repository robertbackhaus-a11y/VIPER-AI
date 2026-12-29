# Watchlist

## Zweck und fachlicher Hintergrund

Die **Watchlist** sammelt Wertpapiere, die Sie beobachten oder für einen Einstieg in Betracht ziehen, und gehaltene Werte, die Sie besonders verfolgen. Für jeden Eintrag zeigt sie Kurs, Bewertung und Risiko: Schlusskurs, Abstand zum 52-Wochen-Hoch, Ihren Wunschkurs, ein Risiko von 1 bis 100, KGV, FCF-Rendite und Verschuldung, dazu die Einstufung für einen Swing-Einstieg, den Status im Einstiegsplan und die Nachrichtenlage. Hier legen Sie auch Strategie, Priorität, Wunschkurs und Sektor fest und nehmen neue Wertpapiere in den Datenbestand auf. Der Momentum-Score der Engine steht nicht mehr in der Tabelle; er bleibt Grundlage von Einstufung und Planner.

Die Watchlist ist global: Sie gilt für alle Depots. Strategien sind dagegen depotbezogen; eine in Gesamt gesetzte Strategie gilt für das Standard-Depot.

## Oberfläche

![Watchlist](../images/watchlist.png)

Oben: Zahl der Einträge, davon im Bestand, Stand; Suche nach Symbol, Name oder ISIN; Filter nach Status, Strategie und Datenqualität; darunter **Zur Watchlist hinzufügen** und **Neues Wertpapier aufnehmen**. Die Tabelle (im Bild) scrollt in sich, auf schmalen Bildschirmen auch seitlich.

1. **Name**, darunter klein das Symbol; „im Bestand“, wenn gehalten; ⚠, wenn die Datenqualität nicht OK ist (Grund im Tooltip); ISIN im Tooltip
2. **Kurs** mit Handelswährung (Kursdatum im Tooltip) und **Zum Hoch**
3. **Wunschkurs**, editierbar, darunter der Abstand oder „erreicht“
4. **Risiko** 1 bis 100 (Jahresschwankung im Tooltip); Standardsortierung aufsteigend
5. **KGV**, rechts daneben **FCF-Rendite** und **Verschuldung**; weiter rechts Strategie, Sektor, Priorität, Einstufung, Einstieg, News und die Knöpfe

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

### Strategie, Priorität, Wunschkurs und Sektor setzen

1. In der Tabelle Strategie, Priorität (ganze Zahl, höher = wichtiger bei Gleichstand), Wunschkurs und Sektor wählen.
2. Der Wunschkurs ist eine Zahl größer als 0 in der Handelswährung des Wertpapiers (Komma oder Punkt); ein leeres Feld löscht ihn.
3. **Übernehmen** speichert in der Reihenfolge Strategie, Priorität, Wunschkurs, Sektor; ein Fehler stoppt die Folge.
4. Weder Strategie noch Wunschkurs erzeugen eine Order oder eine Kampagne; der Wunschkurs ändert keine Planner-Entscheidung.

### Entfernen

**Entfernen** nach Bestätigung. Einstiegsgrund, These oder Notizen des Eintrags werden mit entfernt; das Wertpapier selbst und seine Transaktionen bleiben.

## Kennzahlen, Berechnung und Datenquellen

| Spalte | Bedeutung |
|---|---|
| Kurs | letzter Schlusskurs (unbereinigt) in der Handelswährung; Kursdatum im Tooltip |
| Zum Hoch | Abstand des Kurses zum höchsten Schlusskurs der letzten 52 Wochen in Prozent, aus bereinigten Kursen (0 = am Hoch); ab 30 Kurstagen |
| Wunschkurs | Ihr Einstiegswunsch; Abstand = (Kurs / Wunschkurs − 1) × 100; bei Kurs ≤ Wunschkurs „erreicht“. Sortiert wird nach dem Abstand |
| Risiko | Rang der Jahresschwankung (252 Handelstage, braucht 253 Kurse) unter allen Aktien der Watchlist: max(1, round(100 × Platz / Anzahl)), 1 = ruhigste. Immer die ganze Watchlist, unabhängig von Depot und Filter. ETFs zählen nicht mit („—“); bei weniger als 20 bewertbaren Aktien nur die Schwankung im Tooltip |
| KGV | Kurs-Gewinn-Verhältnis (TTM) aus der letzten berechneten Bewertung, Stichtag im Tooltip; „Verlust“, wenn der Jahresüberschuss nicht positiv ist |
| FCF-Rendite | Free Cashflow (TTM) im Verhältnis zum Börsenwert in Prozent, aus derselben Bewertung |
| Verschuldung | (Finanzschulden − Cash) / Free Cashflow (TTM) in Jahren; „netto keine“ bei Nettoschulden ≤ 0; „kein Überschuss“ bei Free Cashflow ≤ 0; bei Banken und Versicherern „—“, wenn die Branche im Security Master sie erkennen lässt |
| Einstufung | Ergebnis der Swing-Freigabe: PROMOTE (freigegeben), KEEP_WATCHING (weiter beobachten), REJECT, DATA_INSUFFICIENT |
| Einstieg | Status im Einstiegsplan des [Planners](planner.md), zum Beispiel ENTRY_READY oder WAIT_FOR_TRIGGER |
| News | Symbol der Nachrichtenlage des Market-Intelligence-Berichts (‼ hohe Aufmerksamkeit, ! Aufmerksamkeit, ✓ unauffällig, ? nicht verfügbar); Text im Tooltip |
| Sektor | Sektor-Gruppe; „(lokal)“ = aus der lokalen Zuordnung |

Ein fehlender Wert ist „—“, der Grund steht im Tooltip; geschätzt oder ersetzt wird nichts. Leere Werte stehen beim Sortieren immer am Ende.

Quellen: Kurse (Yahoo), berechnete Bewertungen (Aufgabe Fundamentals + Valuation), Engine-Bewertung, Market-Intelligence-Bericht (Aufgabe Market Intelligence), Sektorkarte.

## Ergebnisse richtig lesen

- **„erreicht“ ist kein Kaufsignal.** Erst wenn die Einstufung PROMOTE ist und der Planner ENTRY_READY meldet, plant VIPER-AI einen Einstieg ein, und auch dann nur als Simulation.
- **Risiko ist relativ.** 80 heißt: ruhiger als nur 20 % der Aktien Ihrer Watchlist. Ändert sich die Watchlist, ändern sich die Werte.
- **Niedriges KGV allein ist kein Schnäppchen.** Es beruht auf vergangenen Gewinnen; erwartete Gewinne zeigt VIPER-AI nicht.
- **„News-Bericht fehlt“:** Der Market-Intelligence-Bericht ist nicht vorhanden oder älter als 24 Stunden.

## Beispiel

Voltchip Semiconductor (VCHP) ist im Bestand, Kurs 64,56 USD, Wunschkurs 55: Abstand +17,4 %. Risiko 12 heißt, nur wenige Aktien der Watchlist schwanken weniger. Hafenstadt Logistik (HSL) notiert mit 81,87 EUR unter dem Wunschkurs 85,96 und ist „erreicht“; geplant wird dadurch nichts. Kupferberg Minen (KBM) zeigt beim KGV „Verlust“ und braucht bei der Verschuldung 37 Jahre Free Cashflow für die Nettoschulden.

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
| ⚠ am Namen, „Daten unzureichend“ | Weniger als 30 Kurstage | Historie abrufen ([Stammdaten](masterdata.md)) |
| Risiko „—“ | ETF, weniger als 253 Kurse oder weniger als 20 bewertbare Aktien | Grund im Tooltip; mehr Historie oder mehr Aktien auf der Watchlist |
| KGV, FCF-Rendite, Verschuldung „—“ | Keine berechnete Bewertung oder ein Wert fehlt | Fundamentaldaten ergänzen ([Stammdaten](masterdata.md)), Aufgabe Fundamentals + Valuation ausführen ([Aufgaben](tasks.md)) |
| Wunschkurs wird nicht gespeichert | Keine Zahl größer als 0 | Zahl mit Komma oder Punkt eingeben, leer zum Löschen |
| Sektor fehlt | Symbol nicht in der Sektorkarte | Sektor in der Tabelle wählen (lokale Zuordnung) |
| Strategie-Änderung ohne Wirkung im Depot | In Gesamt gesetzt (gilt für das Standard-Depot) | Im gewünschten Depot setzen |
