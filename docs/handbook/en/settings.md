# Settings

## Purpose and background

The **Einstellungen und Diagnose** (settings and diagnostics) page (gear at the top right) shows what VIPER-AI is working with (paths, database, Ollama), changes the few interface settings and manages the **depots**.

## The screen

![Settings](../images/settings.png)

1. **Diagnose** (diagnostics): database and status, log folder, task definitions, settings file, engine folder, Ollama URL, model, reachability, version
2. **Einstellungen** (settings): Ollama URL, Ollama model (chosen from the installed models), database, refresh (seconds), thinking in chat
3. **Depots**: name, transactions, positions, status; rename, deactivate/activate, delete; create a new depot
4. **Tool-Klassifikation** (tool classification): which tools are read-only and which actions the interface may perform

## Step by step

### Choosing the Ollama model

1. Start Ollama.
2. Under **Ollama-Modell** choose one of the installed models (a model that is not installed is marked).
3. **Speichern** (save). The status at the top right turns green.

### Creating, renaming, deactivating a depot

1. Under **Depots** enter a name, **Depot anlegen** (create depot).
2. **Umbenennen** (rename) changes the name.
3. **Deaktivieren** (deactivate) hides a depot from Gesamt and the switch; the data remains.
4. **Löschen** (delete) works only without transactions; the default depot always remains.
5. Then set the new depot's strategy in [Depot strategy](depot-strategy.md).

## Metrics, calculation and data sources

The settings are stored in `settings.json` in the settings folder (Windows `%LOCALAPPDATA%\VIPER-AI`). Without a database setting `<installation folder>\data\trading.db` applies. **Aktualisierung (Sekunden)** (refresh in seconds) comes from the former desktop interface and is stored but not used by the web interface: it loads data when a page opens and with "Neu berechnen".

## Reading the results

- **Database status OK**: file exists, readable, schema matches.
- **Ollama erreichbar: Ja, gewähltes Modell vorhanden: Ja** (Ollama reachable: yes, selected model present: yes): chat and analyses are ready.
- **Gesamt** combines all active depots; deactivated ones do not count.

## Example

For a second person you create the depot "Charlotte", import their broker export with target depot "Charlotte" and store an investment goal of its own in the depot strategy. The switch then shows "Robert", "Charlotte" and "Gesamt".

## How it works with other functions

- Depots: basis of the depot switch on every page and of the [depot strategy](depot-strategy.md).
- Ollama: [Chat](chat.md), [Intelligence](intelligence.md).
- Database path: all pages.

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Model list empty | Ollama not reachable | start Ollama, check the URL (default `http://127.0.0.1:11434`) |
| Database status error | wrong path | correct the path, save, reload the page |
| Depot cannot be deleted | it has transactions or is the default depot | deactivate instead of delete |

Caution: the settings file applies to all VIPER-AI installations of the same Windows user. A test or second installation therefore reads the same database unless it is started with its own database (`--db`).
