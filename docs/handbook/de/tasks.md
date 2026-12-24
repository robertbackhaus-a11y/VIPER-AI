# Aufgaben

## Zweck und fachlicher Hintergrund

VIPER-AI braucht aktuelle Daten: Tageskurse, Devisenkurse, Nachrichten, Fundamentaldaten und ETF-Zusammensetzungen. Diese laden sieben **Aufgaben** (Tasks), die die Aufgabenplanung des Betriebssystems (Windows-Aufgabenplanung bzw. systemd-Timer unter Linux) regelmäßig startet. Die Seite **Aufgaben** zeigt Zeitplan, Zustand, letzten Lauf und Datenstand jeder Aufgabe und überträgt Änderungen in die Aufgabenplanung. Der Web-Server selbst startet nie eine Aufgabe von sich aus.

## Oberfläche

![Aufgaben](../images/tasks.png)

1. **Kopf** mit Zahl der Tasks, veralteten Daten, Hinweisen und Stand
2. **Deployen**: überträgt alle Definitionen in die Aufgabenplanung
3. **Datenstand** je Aufgabe (rot „veraltet“, wenn zu alt)
4. **ETF-Datenstand**: Stand und Status der ETF-Holdings

Je Aufgabe: Zeitplan (Uhrzeit(en), Tag), **Speichern**, ⚠ bei Abweichung zwischen VIPER-Definition und Aufgabenplanung, **Aktiv**, Status mit letztem Lauf, Datenstand, letzter Erfolg, nächster Lauf. Ein Klick auf eine Aufgabe zeigt das Log-Ende.

## Schritt für Schritt

1. Nach der Installation oder einem Update: **Deployen**. Fehlende Aufgaben werden angelegt, abweichende angepasst.
2. Zeitplan ändern: Uhrzeit(en) und Tag eintragen, **Speichern**. Die Änderung wird sofort übertragen.
3. Aufgabe aussetzen: **Aktiv** abwählen.
4. Sofort ausführen: **Jetzt ausführen** (nach Bestätigung); die Seite verfolgt den Lauf bis zum Ende.
5. Fehler prüfen: Aufgabe anklicken, **Log** lesen.
6. Löschen und **Wiederherstellen** holt die eingebaute Definition zurück.

## Kennzahlen, Berechnung und Datenquellen

| Aufgabe | Inhalt | Zeitplan (Ortszeit) |
|---|---|---|
| Marktdaten | Tageskurse aller gehaltenen und beobachteten Wertpapiere (Yahoo) | täglich 17:15 |
| FX-Kurse | EZB-Referenzkurse (USD, GBP, AUD, KRW, CNY, NZD) | täglich 17:20 |
| Events / News | Nachrichten und Unternehmenstermine | täglich 17:25 |
| Fundamentals + Valuation | SEC-Daten, Investor-Relations-Berichte, Bewertungskennzahlen | sonntags 10:00 |
| Candidate Discovery | Suche nach Swing-Kandidaten in einem festen Universum liquider Large Caps | täglich 17:35 |
| Market Intelligence | Bericht über Nachrichtenlage und Aufmerksamkeit | täglich 08:15 und 17:45 |
| ETF-Daten | Holdings und Sektorverteilungen der ETFs | sonntags 11:00 |

Verpasste Läufe werden nachgeholt, sobald der Rechner wieder läuft. Ein zweiter gleichzeitiger Lauf derselben Aufgabe wird verhindert. Die Aufgaben laufen unter dem angemeldeten Benutzer ohne gespeichertes Passwort.

## Ergebnisse richtig lesen

- **Datenstand „veraltet“** heißt: Die Daten sind älter als erwartet. Kurse gelten nach 5 Tagen als veraltet, der Market-Intelligence-Bericht nach 24 Stunden.
- **„kein Report – veraltet“** bei Discovery oder Market Intelligence: Der letzte Lauf hat keinen gültigen Bericht hinterlassen.
- **⚠** neben dem Zeitplan: Die Aufgabe wurde außerhalb von VIPER-AI geändert; **Deployen** stellt die VIPER-Definition wieder her.
- **Hinweis zum Runtime-Root**: Die Aufgaben arbeiten mit dem Datenordner der Installation. Steht dort ein anderer Ordner als der, für den deployt wird, verweigert VIPER-AI das Deployen.

## Beispiel

Nach einem Urlaub zeigt die Seite „Daten veraltet: Candidate Discovery, Market Intelligence, ETF-Daten“. Die täglichen Aufgaben holen ihre Läufe beim nächsten Start nach. Für einen sofortigen Stand wählen Sie bei Marktdaten **Jetzt ausführen**, danach im [Dashboard](dashboard.md) **Neu berechnen**.

## Zusammenspiel mit anderen Funktionen

Alle Seiten lesen die Daten dieser Aufgaben: Kurse für [Portfolio](portfolio.md) und [Planner](planner.md), Fundamentaldaten für [Entscheidungsunterstützung](decision-support.md) und [Intelligence](intelligence.md), Nachrichten für [Monitoring](monitoring.md) und [Watchlist](watchlist.md), ETF-Daten für [Sektoren](sectors.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Status „Fehler“ | Netzwerk, Quelle nicht erreichbar | Log lesen; Lauf wiederholen |
| Deployen verweigert | Umgebungsvariable `VIPER_TRADING_ROOT` zeigt auf einen anderen Ordner | Variable korrigieren oder entfernen |
| Aufgabe läuft nicht nach Neustart | deaktiviert oder nicht deployt | Aktiv setzen, **Deployen** |
| ETF-Holdings „fehlt“ | Anbieter liefert keine Daten | Erwartet für manche ETFs |
