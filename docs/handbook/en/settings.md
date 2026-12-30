# Settings

## Purpose and background

The **Einstellungen und Diagnose** (settings and diagnostics) page (gear at the top right) shows what VIPER-AI is working with (paths, database, Ollama), changes the few interface settings and manages the **depots**.

## The screen

![Settings](../images/settings.png)

1. **Diagnose** (diagnostics): database and status, log folder, task definitions, settings file, engine folder, Ollama URL, model, reachability, version
2. **Einstellungen** (settings): language (Deutsch or English), language model provider (Ollama, Basalt, OpenAI, Anthropic), URL and model per provider (chosen from the models of the active provider), database, refresh (seconds), thinking in chat
3. **Depots**: name, transactions, positions, status; rename, deactivate/activate, delete; create a new depot
4. **Tool-Klassifikation** (tool classification): which tools are read-only and which actions the interface may perform

## Step by step

### Choosing the language

1. Under **Sprache / Language** choose Deutsch or English.
2. **Save.** The page reloads and shows menus, tables, messages, numbers and dates in the chosen language (German: 1.234,56 € and 29.12.2026, English: 1,234.56 € and 29 Dec 2026). The user guide opens in the same language.
3. Chat and Intelligence answer in the chosen language. Stored analyses and chat histories stay in the language they were created in.

Input follows the language: German with a decimal comma (a point is accepted too), English with a decimal point and optional thousands commas. Import files keep their own number format chosen per column. The command line, the logs of the scheduled tasks and the MCP server for external clients stay German.

### Choosing the Ollama model

1. Start Ollama.
2. Under **Ollama-Modell** choose one of the installed models (a model that is not installed is marked).
3. **Speichern** (save). The status at the top right turns green.

### Choosing the language model provider

Chat and Intelligence use the provider under **KI-Anbieter**:

| Provider | Runs | Default | API key |
| --- | --- | --- | --- |
| Ollama | local | `http://127.0.0.1:11434` | none |
| Basalt | local ([Basalt](https://github.com/jesdga95/basalt), OpenAI-compatible API) | `http://127.0.0.1:8080/v1`, model `qwen4` (alias from `basalt_config.json`) | only if the server runs with `--api-key`: `BASALT_API_KEY` |
| OpenAI | cloud | `https://api.openai.com/v1`, model `gpt-6.2-sol` | `OPENAI_API_KEY` |
| Anthropic | cloud | model `claude-opus-5-6` | `ANTHROPIC_API_KEY` |

1. Choose the provider, check URL and model, **Speichern** (save).
2. Store, change or remove the API key in the provider section. The key is kept outside `settings.json` (its own file in the settings folder). Alternatively set it as a user environment variable (Windows: `setx OPENAI_API_KEY "…"`) and restart VIPER-AI; a key from the environment variable is still preferred.
3. The **Verbindung testen** (test connection) button checks authentication, endpoint and model selection separately; the message names the step that failed instead of a general provider error.
4. The page opens at once, even when the provider cannot be reached. The model list of the provider chosen in the form then loads on its own and appears in the provider section; changing the provider reloads it and turns the model field into a selection. The diagnosis also fills in afterwards.

With OpenAI and Anthropic the chat questions, the results of the read-only tools and the analysis context go to the cloud provider. With Ollama and Basalt everything stays on the computer.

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
- **<provider> erreichbar: Ja, gewähltes Modell vorhanden: Ja** (reachable: yes, selected model present: yes): chat and analyses are ready.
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
