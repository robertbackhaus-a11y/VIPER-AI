# RS04 – Historische Stressphasen: Rekonstruierbarkeit und die zwei Sichtweisen

Stand: v1.9.0 · Modul: `tools/trading/historical_stress_phases.py` · Tests: `tests/test_historical_stress_phases.py`

## 1. Was das Modul liefert

`historical_stress_phases` beantwortet eine Frage: **Wie viel einer historischen Stressphase ist aus den in der VIPER-Datenbank
bereits vorhandenen Kurs- und FX-Daten überhaupt rekonstruierbar?** Es werden keine Kurse ergänzt, nichts rekonstruiert und
keine neue Datenquelle angefasst. Genutzt werden ausschließlich `portfolio_history` (`portfolio_history`, `performance`, `holdings`),
`portfolio_risk_profile.max_drawdown`, `portfolio_scope` (Einzeldepot/Gesamt), `fx_resolver` und `trading_analytics.quality_status`.

Die Nutzlast enthält zwei ausdrücklich getrennt benannte Sichtweisen:

| Sichtweise | Schlüssel in der Nutzlast | Bedeutung |
| --- | --- | --- |
| (a) tatsächliche historische Depotentwicklung | `actual_development` | Wertverlauf des Depots **im Zeitraum**, aus den damals getätigten Transaktionen und den damals gespeicherten Kursen: zeitgewichtete Rendite (TWR), Netto-Zuflüsse, Dividenden und der größte Rückgang im Zeitraum (flussbereinigt). |
| (b) hypothetische Anwendung historischer Renditen auf heutige Bestände | `hypothetical_on_current_holdings` | Die Renditen des Zeitraums werden auf die **heutigen** Stückzahlen angewendet. Die heutigen Bestände existierten im Zeitraum nicht. |

Beide Sichtweisen werden nie zu einer Zahl zusammengefasst.

## 2. Abdeckungsregel

Eine Position gilt für eine Phase nur dann als **abgedeckt**, wenn ihre gespeicherte Kursreihe den Fensterbeginn erreicht (erster Kurs
höchstens die zulässige Kursalter-Toleranz nach Fensterbeginn), mindestens zwei Kurse im Fenster liegen und für eine Fremdwährung ein
FX-Kurs vorhanden ist. Eine Reihe, die erst mitten im Fenster beginnt, liefert nur ein Teilfenster; sie wird als Teilfenster
gekennzeichnet und geht **nicht** in die hypothetische Summe ein.

Die Phase ist „vollständig“, wenn alle heutigen Positionen abgedeckt sind, „teilweise“, wenn mindestens eine abgedeckt ist, sonst
„nicht rekonstruierbar“. Die hypothetische Veränderung bezieht sich nur auf die abgedeckten Positionen; ihr Anteil am heutigen
Marktwert steht als `covered_value_pct` daneben.

## 3. Befund zur Datenlage (qualitativ)

Gegen eine Kopie der Produktionsdatenbank geprüft. Die Finanzkrise 2008 ist **nicht rekonstruierbar**: für keinen heutigen Bestand ist
ein Kurs aus diesem Zeitraum gespeichert. Die Phasen 2020 und 2022 sind **teilweise** rekonstruierbar; der Großteil der Kursreihen
beginnt erst später. Konkrete Werte, Positionen und Depotnamen stehen bewusst nicht in diesem Dokument (öffentliches Repository).

## 4. Freie Zeiträume

Neben den drei vorbelegten Phasen kann ein beliebiger Zeitraum (`YYYY-MM-DD` bis `YYYY-MM-DD`) über die Seite „Risiko & Szenarien“
oder das MCP-Werkzeug `get_risk_scenarios` (`phase_start`, `phase_end`) ausgewertet werden. Es gelten dieselben Regeln.

## 5. Grenzen

- Keine Ersatzkurse, keine künstliche Rekonstruktion, keine neue Datenquelle, kein Backfill.
- Fehlende Historien werden je Position benannt (Kurszeilen im Fenster, Qualitätsstatus, FX-Verfügbarkeit, Teilfenster), nicht substituiert.
- Die Rendite einer Phase ist die Veränderung vom Anfang bis zum Ende des Fensters; der Einbruch innerhalb der Phase steht für Sicht (a)
  als größter Rückgang daneben.
