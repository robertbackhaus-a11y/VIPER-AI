# Benchmarking

Wie hätte sich eine vorab gewählte Alternative im selben Zeitraum entwickelt? Wählen Sie oben ein Depot oder Gesamt. Öffnen Sie [Depotstrategie](depot-strategy.md). Jede Sicht hat eine eigene Historie. Gesamt umfasst die aktiven Depots und hat eine eigene Referenz.

## Benchmarks verwalten

Öffnen Sie Benchmarking und dort „Benchmarks verwalten“ (dieselbe Verwaltung steht auch in der
Depotstrategie). Eine Benchmark besteht aus einem oder mehreren Wertpapieren mit Gewichten, die zusammen
genau 100 % ergeben: ein einzelner Index, ein einzelner ETF oder eine gewichtete Kombination. Index und ETF
bleiben getrennte Typen: die Kursart entscheidet, wie die Reihe gelesen wird, nicht der Name.

1. Unter „Neue Benchmark“ Namen eingeben, je Zeile Wertpapier, Kursart und Gewicht wählen. „+ Referenz“
   fügt eine Zeile hinzu, „Entfernen“ entfernt genau die Zeile, in der der Button steht.
2. „Benchmark anlegen“ speichert. Ungültige Eingaben werden mit einem konkreten Hinweis abgewiesen, zum
   Beispiel fehlendes Wertpapier, doppeltes Wertpapier, Gewicht außerhalb 0–100 % oder eine Summe ungleich
   100 %.
3. „Bearbeiten“ lädt eine Benchmark in die Maske; „Änderungen speichern“ übernimmt neue Komponenten und
   Gewichte. „Umbenennen“ springt direkt in das Namensfeld.
4. „Löschen“ entfernt nur die Definition. War sie Standardbenchmark einer Sicht, ist danach keine gesetzt.
   Gespeicherte Depotzuordnungen und ihre Historie bleiben erhalten.

Unter „Zuordnung dieser Sicht“ lassen sich einzelne historische Zuordnungen gezielt löschen, zum Beispiel
eine fehlerhafte Mischung ab einem bestimmten Stichtag. Der Vergleich rechnet danach mit den verbleibenden
Einträgen.

### Standardbenchmark je Sicht

Die Standardbenchmark gilt pro Sicht, also je Depot oder für Gesamt, und wird auf der Seite Benchmarking
vorausgewählt und berechnet. Ein Depot übernimmt die Standardbenchmark von Gesamt nicht. „Keine
Standardbenchmark“ entfernt sie wieder. Sie überschreibt keine individuelle Zuordnung: Eine gespeicherte
Historie bleibt unverändert.

Mitgeliefert wird MSCI World. Eine verifizierte Indexreihe liegt nicht vor (IE00B4L5Y983 ist der iShares
Core MSCI World ETF, nicht der Index). Deshalb wird der SPDR MSCI World UCITS ETF (IE00BFY0GT14) mit
bereinigter Kurshistorie als „MSCI World (ETF, bereinigt)“ angeboten und als „Ersatzreferenz“ gekennzeichnet,
sobald seine Kurse vorhanden sind. Die Migration `Migrate-TradingBenchmarkDefinitions.py --write` lässt sich
beliebig oft ausführen: Die Standardreferenz wird an ihrem Inhalt erkannt, auch nach einer Umbenennung, und
nie doppelt angelegt. Es werden keine künstlichen Kurse, Depotpositionen oder Transaktionen erzeugt.

## Referenzen einrichten

1. Prüfen Sie in den Stammdaten Symbol, Währung und Anbieterkennung. Fehlt ein Wert, erfassen Sie ihn über die Wertpapieranlage auf der Watchlist. Wählen Sie Index oder ETF und hinterlegen Sie das genaue Yahoo-Symbol, bei Indizes gegebenenfalls mit ^. Ein Watchlist-Eintrag ist optional.
2. Wählen Sie in der Depotstrategie unter Benchmark einen Stichtag mit Schlusskursen. Eine frühere Zuordnung lässt sich nur anhand tatsächlich belegter Anlageziele sinnvoll nachtragen.
3. Wählen Sie die Referenz und die Kursart. Ein Kursindex verwendet den Schlussstand ohne Ausschüttungen. Beim Total-Return-Index enthält der veröffentlichte Schlussstand die Wiederanlage. Prüfen Sie beim Anbieter, ob er brutto oder netto rechnet. ETF bereinigt nutzt ausschließlich adjusted_close. Dessen Ausschüttungs- und Splitbehandlung bestimmt der Anbieter. Die Auswahl klassifiziert die Reihe. Sie berechnet keine fehlenden Dividenden.
4. Setzen Sie für eine Referenz 100 %. Ergänzen Sie für einen Mix weitere Zeilen über + Referenz und verteilen Sie genau 100 %. Jedes Wertpapier darf einmal vorkommen.
5. Speichern Sie. Prüfen Sie den neuen Eintrag in der Historie. Bei einem Wechsel speichern Sie die komplette Zielmischung mit neuem Datum. Je Stichtag ist eine Zuordnung möglich. Der bisherige Korb gilt bis zum Schlusskurs, der neue ab diesem Schlusskurs für das folgende Intervall.
6. Aktualisieren Sie Marktdaten und Wechselkurse über die vorhandenen Aufgaben. Der Kursimport berücksichtigt gespeicherte Referenzen. Bei einer Lücke prüfen Sie Symbol, Quelle, Kursart und Datum. Die Zuordnung erzeugt weder einen Kauf noch eine Depotposition.

![Abbildung 1 – Depotstrategie, Gesamt. Fiktive Referenzen AAA und BBB, 60 % Total Return und 40 % bereinigter ETF.](../images/benchmark-strategy-de.png)

## Einen Vergleich lesen

Öffnen Sie Benchmarking. Wählen Sie oben direkt eine verfügbare Benchmark aus. Die Umschaltung ändert die 
Depotstrategie nicht: Es wird nur die Vergleichsreihe für diese Anfrage gewechselt. Der gesamte gewählte 
Zeitraum wird gegen die ausgewählte Benchmark berechnet. Die historisch zugeordnete Depotbenchmark bleibt 
als eigene Auswahl erhalten. Eine temporäre Vergleichsauswahl verändert keine gespeicherte Benchmark-Historie; 
die Auswahl gilt nur für die aktuelle Ansicht.

Öffnen Sie Benchmarking. Wählen Sie 1M, 3M, 6M, 1J, 3J, 5J, MAX oder den eigenen Zeitraum mit zwei Handelstagen. Die festen Fenster enden am letzten gespeicherten Handelstag der Depotwerte. Liegt Beginn oder Ende auf einem Tag, an dem nicht alle Referenzen notiert sind, gilt der letzte gemeinsame Schlusskurs innerhalb von sieben Tagen. Ein Zuordnungsdatum am Wochenende wirkt ab dem ersten folgenden Schlusskurs, ein Wechsel an einem Ruhetag zum letzten gemeinsamen Schluss beider Körbe davor. MAX beginnt mit der späteren Grenze aus erster Bewertung und erster Zuordnung. Prüfen Sie die tatsächlichen Daten über den Kennzahlen. Die aktuelle Benchmark steht oben, die für den Zeitraum wirksamen Einträge unter der Grafik.

![Abbildung 2 – Demo über ein Jahr. Durchgezogenes Depot und gestrichelte Benchmark starten bei 100.](../images/benchmark-benchmark-de.png)

Die fiktive Auswertung zeigt 41,27 % gegenüber 33,91 %. Die Differenz beträgt 7,36 Prozentpunkte. Relativ zum Endwert der Benchmark liegt das Depot 5,50 % höher. Die Kurven zeigen auch, wann der Vorsprung entstand. Über Dashboard, Review, Monitoring, Intelligence und Chat gelangen Sie direkt zum Vergleich. Die Kurzzeile dort zeigt den gesamten belegten Zeitraum (MAX) mit Datumsangaben.

## Berechnung in EUR

- Zeitgewichtete Rendite. Der Tagesfaktor ist (Endwert − Nettozufluss + Nettodividenden) geteilt durch den vorherigen Depotwert. Käufe, Verkäufe und Überträge sind externe Flüsse des Wertpapierbestands. Gebühren und Steuern folgen der Depotperformance. Dividenden sind Ertrag. Die Multiplikation der Faktoren ergibt den Endstand bei Start 100. Ein reiner Zukauf von 200 EUR bei 1.000 EUR und einem Endwert von 1.200 EUR bringt 0 %.
- Referenz. Je gemeinsamem Intervall wird jeder Schlusskurs zum historischen EUR-Faktor der Engine bewertet. Die Summe der mit den Zielgewichten multiplizierten Kursverhältnisse ist der Intervallfaktor. Die Mischung wird bei jedem gemeinsamen Schluss auf Zielgewichte zurückgesetzt. Beispiel mit 60/40 und +10 % bzw. −5 % ergibt +4 %. Wechsel werden ohne Sprung verkettet. Kosten des Umschichtens fehlen.
- Kumuliert bedeutet Endstand minus 100. Die Differenz ist Depot minus Benchmark in Prozentpunkten. Relativ bedeutet 100 × (Depotendstand / Benchmarkendstand − 1). Ab 365 Kalendertagen gilt geometrisch (Endstand / 100) hoch (365 / Tage) minus 1 für die Jahresrendite.
- Für die Depotbewertung gelten die bestehenden Kursalters- und FX-Regeln. Die Referenz benötigt eindeutige positive Kurse derselben Quelle und Währung je Teilreihe. Fehlende Kurse werden weder interpoliert noch fortgeschrieben: An einzelnen Tagen ohne Referenzkurs (abweichende Feiertage) werden Depot und Benchmark bis zum nächsten gemeinsamen Schlusskurs verglichen, die Seite nennt die Zahl dieser Tage. Lücken von mehr als sieben Kalendertagen verhindern den Vergleich. Bei fehlender Deckung erscheint der Grund. Wählen Sie dann einen belegten Zeitraum. Ein Kursindex kann gegenüber einem ausschüttenden Depot systematisch zurückliegen.

## Risiko und Erholung

Grundlage sind identische Intervalle der beiden Wertindizes. Die Standardabweichung verwendet die Grundgesamtheit. Annualisierung mit der Wurzel aus 252 setzt typische Handelsintervalle voraus. Kurze Reihen und unterschiedliche Handelskalender begrenzen die Aussagekraft.

| Kennzahl | Berechnung und Interpretation |
|---|---|
| Volatilität | Standardabweichung der Intervallrenditen × √252. |
| Maximaler Drawdown | Tiefster prozentualer Rückgang von einem vorangehenden Hoch im Fenster. |
| Erholung | Kalendertage vom Tief bis zum Wiedererreichen des Hochs. Ein Strich bedeutet keine beobachtete Erholung oder keinen Rückgang. |
| Beta | Kovarianz von Depot und Benchmark geteilt durch Benchmarkvarianz. 1 steht für gleich starke lineare Reaktion. |
| Tracking Error | Standardabweichung der Differenzen der Intervallrenditen × √252. |
| Information Ratio | Durchschnittliche Differenz × 252 geteilt durch Tracking Error in gleicher Einheit. |
| Sortino | Mittlere Intervallrendite × √252 geteilt durch die Wurzel des Mittels der quadrierten negativen Renditen. Positive Intervalle zählen im Nenner als null. Zielrendite 0 %. |
| Sharpe | Überschuss gegenüber einer laufzeitgerechten risikofreien EUR-Reihe je Einheit Volatilität. Diese Reihe fehlt. |

Beta, Tracking Error, Information Ratio und Sortino benötigen mindestens 20 Intervalle. Bei fehlender Streuung des Nenners bleibt der Quotient leer. Ein Strich steht für einen nicht bestimmbaren Wert.

## Ergebnisbeiträge und Grenzen

Wählen Sie unter den Beiträgen Position, Sektor, Strategie oder Kurswährung. Investment Review summiert das absolute EUR-Ergebnis zwischen den Schlussbewertungen einschließlich Nettodividenden. Positionen werden nach Symbol zusammengefasst. Die Strategie gilt bei Eröffnung, der Sektor folgt der verfügbaren Zuordnung. Die Kurswährung gruppiert Ergebnisse und misst keinen isolierten Wechselkurseffekt. Unbekannte Beträge verhindern eine vollständige Gruppensumme.

Das Ergebnis in EUR hängt vom eingesetzten Kapital ab. Es lässt sich nicht unmittelbar in zeitgewichtete Prozentpunkte umrechnen. Die verfügbare Cashinformation liefert keine vollständige historische Cashrendite. Ohne historische Indexbestandteile, Gewichte und Einzelrenditen ist nur die Gesamtdifferenz belastbar. Chat und Intelligence interpretieren berechnete Werte. Es werden keine Orders ausgelöst.

[Zurück zum Handbuch](README.md)
