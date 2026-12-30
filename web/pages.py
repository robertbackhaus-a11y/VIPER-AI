# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The endpoints behind the pages that replace the desktop GUI (M3): planner, watchlist with its actions, master data, sectors and single-name
exposure, tasks, transaction import, settings and diagnostics.

Every endpoint does what the matching handler of ``gui/app.py`` does - the same tool, the same arguments, the same view model, the same order of
writes - so the wording, the checks and the safety rules stay those of the desktop GUI.  Nothing here computes trading figures.
"""

from __future__ import annotations

import asyncio
import logging
import ntpath
import os
import re
import time
import uuid
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, Response

from .deps import effective as vm_effective
from .deps import i18n
from .deps import onboarding as vm_onboarding
from .deps import portfolio as vm_portfolio
from .deps import sectors as vm_sectors
from .deps import settings as settings_mod
from .deps import task_definitions, tool_policy
from .deps import tasks as vm_tasks
from .deps import transaction_import as vm_import
from .deps import watchlist as vm_watchlist
from .deps import watchlist_edit as vm_edit
from .engine import PORTFOLIO
from .views import jsonable
from viper_ai.shared.i18n import T, texts

IMPORT_DIR_NAME = "web-import"  # uploaded export files: <settings folder>\web-import (never the trading root, never the package)
MAX_UPLOAD_BYTES = 50_000_000
UPLOAD_KEEP_S = 24 * 3600  # uploaded exports (private broker data) are kept one day: long enough for check, correction and import
TASK_POLL_HINT_S = 3
LOG = logging.getLogger(__name__)  # without a configured handler Python's last-resort handler writes to stderr, i.e. the console or web.log


def _ok(data: Any) -> bool:
    """``McpResult.tool_ok`` of a direct call: the call returned and the tool did not report ``ok: false``."""
    return not (isinstance(data, dict) and data.get("ok") is False)


def _message(data: Any) -> str:
    return str(data.get("message") or data.get("error") or "") if isinstance(data, dict) else ""


def _amount(body: dict, key: str) -> Optional[float]:
    """A number of a form (JSON number or text in the number format of the chosen language); empty = None, anything else is an input error (422)."""
    value = body.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return i18n.parse_number(value) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        raise ValueError(T("{0}: keine Zahl ({1})", key, f"{value!r}")) from None


def register(app: FastAPI, state) -> None:  # noqa: C901 - one flat list of endpoints
    engine = state.engine

    async def act(tool: str, arguments: dict) -> tuple[bool, Any, str]:
        """``(tool_ok, data, message)`` of one GUI action, like ``McpService.call_action``."""
        if not tool_policy.is_gui_action(tool):
            raise HTTPException(403, f"{tool} is not a GUI action")
        try:
            data = await engine.call(tool, **arguments)
        except TypeError as exc:
            return False, None, T("ungültige Argumente: {0}", exc)
        except Exception as exc:  # noqa: BLE001 - shown on the page like a failed MCP call
            return False, None, f"{type(exc).__name__}: {exc}"
        state.forget()
        return _ok(data), data, _message(data)

    # -- planner ----------------------------------------------------------------------------------------------------------------
    @app.get("/api/views/planner")
    async def planner(refresh: bool = False):
        return jsonable(vm_portfolio.build_planner(await state.orchestrator(refresh), datetime.now()))

    # -- watchlist ----------------------------------------------------------------------------------------------------------------
    @app.get("/api/views/watchlist")
    async def watchlist():
        envelope = await engine.read("get_watchlist", limit=200, table=True)
        while isinstance(envelope, dict) and envelope.get("next_offset"):  # the answer is cut at its size budget: fetch the remaining pages
            more = await engine.read("get_watchlist", limit=200, table=True, offset=envelope["next_offset"])
            if not isinstance(more, dict) or more.get("ok") is False or not more.get("rows"):
                break
            envelope = {**more, "rows": envelope["rows"] + more["rows"], "returned": len(envelope["rows"]) + len(more["rows"])}
        vm = vm_watchlist.build_watchlist(envelope, datetime.now())
        sector_ok, sector_hint = vm_edit.sector_editable(vm.sector_groups)
        rows = []
        for row in vm.rows:
            editable, hint = vm_edit.strategy_editable(row)
            rows.append({**jsonable(row), "strategy_editable": editable, "strategy_hint": hint, "sector_editable": sector_ok,
                         "sector_tip": vm_edit.sector_tooltip(row, sector_hint), "sector_options": [[t, v] for t, v in vm_edit.sector_options(row, vm.sector_groups)]})
        out = jsonable(vm)
        out.update(rows=rows, columns=[[k, T(h)] for k, h in vm_watchlist.COLUMNS], numeric=list(vm_watchlist.NUMERIC_COLUMNS), default_sort=vm_watchlist.DEFAULT_SORT,
                   filters=vm_watchlist.filter_options(vm.rows),
                   strategy_options=[[T(t), v] for t, v in vm_edit.STRATEGY_OPTIONS])
        return out

    @app.post("/api/watchlist/add")
    async def watchlist_add(request: Request):
        body = await request.json()
        identifier, priority, dry_run = str(body.get("identifier") or "").strip(), body.get("priority"), bool(body.get("dry_run"))
        if not identifier:
            raise HTTPException(422, T("identifier fehlt"))
        problem = vm_watchlist.check_priority(priority)
        if problem:
            raise HTTPException(422, problem)
        arguments: dict[str, Any] = {"identifier": identifier}
        if dry_run:
            arguments["dry_run"] = True
        elif priority not in (None, ""):
            arguments["priority"] = int(priority)
        ok, data, message = await act("add_watchlist_candidate", arguments)
        return jsonable(vm_watchlist.describe_action(ok, data, message))

    @app.post("/api/watchlist/{security_id}/remove")
    async def watchlist_remove(security_id: int):
        ok, data, message = await act("remove_watchlist_candidate", {"security_id": security_id})
        return jsonable(vm_watchlist.describe_action(ok, data, message))

    def held_in_total(security_id: int) -> bool:
        """The strategy of a held security cannot be changed in the total ("Gesamt"): with per-portfolio strategies it may differ per depot."""
        def check(conn) -> bool:
            if not state.engine.module("portfolio_scope").strategies_available(conn):
                return False
            return conn.execute("SELECT 1 FROM positions WHERE security_id = ? AND shares > 0 LIMIT 1", (security_id,)).fetchone() is not None
        return engine.with_readonly(check)

    @app.post("/api/watchlist/{security_id}/edit")
    async def watchlist_edit(security_id: int, request: Request):
        """"Änderung übernehmen": strategy, then priority, then target entry price, then sector; a failure stops the sequence (``MainWindow.apply_watchlist_edit``).

        Also the strategy edit of the Portfolio page (the same action ``set_security_strategy`` in the depot of the request): ``start_campaign`` /
        ``close_campaign`` confirm the campaign change a held position needs.  In the total no held security gets a new strategy."""
        changes = await request.json()
        if "priority" in changes:
            problem = vm_watchlist.check_priority(changes["priority"])
            if problem:
                raise HTTPException(422, problem)
        if "target_entry" in changes:
            target, problem = vm_watchlist.parse_target_entry(changes["target_entry"])
            if problem:
                raise HTTPException(422, problem)
        if "strategy" in changes and PORTFOLIO.get() is None and await held_in_total(security_id):
            return {"saved": [], "message": jsonable(vm_watchlist.ActionMessage("warning", T(vm_edit.TOTAL_HINT), False, "BLOCKED_TOTAL_VIEW"))}
        steps = []
        if "strategy" in changes:
            arguments = {"security_id": security_id, "strategy": changes["strategy"]}
            arguments.update({flag: True for flag in ("start_campaign", "close_campaign") if changes.get(flag) is True})
            steps.append(("strategy", "set_security_strategy", arguments))
        if "priority" in changes:
            steps.append(("priority", "set_watchlist_priority", {"security_id": security_id, "priority": None if changes["priority"] in (None, "") else int(changes["priority"])}))
        if "target_entry" in changes:
            steps.append(("target_entry", "set_watchlist_target_entry", {"security_id": security_id, "target_entry": target}))
        if "sector" in changes:
            steps.append(("sector", "set_security_sector", {"security_id": security_id, "sector": changes["sector"]}))
        saved, lines = [], []
        for field, tool, arguments in steps:
            ok, data, message = await act(tool, arguments)
            if field == "strategy":
                done, shown = vm_edit.strategy_saved(ok, data), vm_edit.describe_strategy(ok, data, message)
            elif field == "sector":
                done, shown = vm_edit.sector_saved(ok, data), vm_edit.describe_sector(ok, data, message)
            elif field == "target_entry":
                shown = vm_watchlist.describe_action(ok, data, message)
                done = bool(ok and isinstance(data, dict) and data.get("result") == "TARGET_ENTRY_SET")
                if not done:
                    shown = vm_watchlist.ActionMessage(shown.level, T("Der Wunschkurs wurde nicht gespeichert: {0}", shown.text), False, shown.result, shown.tip)
            else:
                done, shown = vm_edit.priority_saved(ok, data), vm_watchlist.describe_action(ok, data, message)
                shown = (vm_watchlist.ActionMessage("info", T("Priorität gespeichert."), True, "PRIORITY_SET") if done
                         else vm_watchlist.ActionMessage(shown.level, T("Die Priorität wurde nicht gespeichert: {0}", shown.text), False, shown.result, shown.tip))
            if not done:
                return {"saved": saved, "message": jsonable(vm_watchlist.ActionMessage(shown.level, "\n".join([*lines, shown.text]), False, shown.result, shown.tip))}
            saved.append(field)
            lines.append(shown.text)
        return {"saved": saved, "message": jsonable(vm_watchlist.ActionMessage("info", "\n".join(lines) or T("Nichts zu speichern."), True))}

    @app.post("/api/onboarding")
    async def onboarding(request: Request):
        """"Neues Wertpapier aufnehmen": ``create=false`` checks (dry run), ``create=true`` creates after a clean check."""
        body = await request.json()
        form = body.get("form") or {}
        arguments = vm_onboarding.form_arguments(**{k: form.get(k, "") for k in ("symbol", "name", "asset_text", "isin", "wkn", "exchange", "currency", "country", "yahoo", "fmp")},
                                                 add_to_watchlist=bool(form.get("add_to_watchlist")),
                                                 priority=None if form.get("priority") in (None, "") else int(form["priority"]))
        missing = vm_onboarding.missing_fields(arguments)
        if missing:
            return {"result": "", "level": "warning", "text": T("Bitte ausfüllen: ") + ", ".join(missing), "lines": [], "can_create": False, "created": False, "existing": None}
        ok, data, message = await act("onboard_security", {**arguments, "dry_run": not body.get("create")})
        return jsonable(vm_onboarding.describe_onboarding(ok, data, message))

    # -- master data ("Stammdaten") -----------------------------------------------------------------------------------------------------
    # Reads go to security_master_edit over a read-only connection; "Vorschläge holen", "Prüfen" and "Speichern" are the two GUI actions of the
    # facade (lookup_security_master, update_security_master), so the page and an MCP client use the same validation and write path.
    def master():
        return engine.module("security_master_edit")

    @app.get("/api/masterdata")
    async def masterdata_gaps(all: bool = False):
        """The securities with master-data gaps (held or on the watchlist; ``all=true``: every active security)."""
        return {"rows": await engine.with_readonly(lambda conn: master().master_gaps(conn, relevant_only=not all)), "gap_texts": master().GAP_TEXT}

    @app.get("/api/masterdata/{security_id}")
    async def masterdata_one(security_id: int):
        data = await engine.with_readonly(lambda conn: master().describe(conn, security_id))
        if not data.get("ok"):
            raise HTTPException(404, T("Wertpapier nicht gefunden"))
        return data

    @app.post("/api/masterdata/{security_id}/lookup")
    async def masterdata_lookup(security_id: int):
        """"Vorschläge holen": Yahoo Finance and SEC are asked; nothing is written."""
        ok, data, message = await act("lookup_security_master", {"security_id": security_id})
        return data if isinstance(data, dict) else {"ok": False, "message": message or T("Keine Vorschläge"), "suggestions": {}, "notes": []}

    @app.post("/api/masterdata/{security_id}")
    async def masterdata_save(security_id: int, request: Request):
        """``save=false`` checks (dry run), ``save=true`` writes; ``expected`` are the values the page showed.  The answer of the action is passed on unchanged."""
        body = await request.json()
        arguments = {"security_id": security_id, "changes": body.get("changes") or {}, "expected": body.get("expected"), "sources": body.get("sources"),
                     "dry_run": body.get("save") is not True}
        ok, data, message = await act("update_security_master", arguments)
        return data if isinstance(data, dict) else {"ok": False, "result": "ERROR", "message": message or T("Aufruf fehlgeschlagen")}

    # -- sectors ------------------------------------------------------------------------------------------------------------------
    @app.get("/api/views/sectors")
    async def sectors():
        overview, exposure = await asyncio.gather(engine.read("get_sector_overview"), engine.read("get_effective_exposure", top=40))
        now = datetime.now()
        vm = jsonable(vm_sectors.build_sectors(overview, now))
        vm["headers"] = {"sectors": texts(vm_sectors.SECTOR_HEADERS), "positions": texts(vm_sectors.POSITION_HEADERS), "etfs": texts(vm_sectors.ETF_HEADERS)}
        eff = jsonable(vm_effective.build_effective(exposure, now, vm_effective.direct_performance(overview)))
        eff["headers"] = {"companies": texts(vm_effective.COMPANY_HEADERS), "etfs": texts(vm_effective.ETF_HEADERS)}
        eff["numeric"], eff["highlight"], eff["default_sort"] = list(vm_effective.NUMERIC_COLUMNS), list(vm_effective.EFFECTIVE_COLUMNS), vm_effective.DEFAULT_SORT_COLUMN
        return {"sectors": vm, "effective": eff}

    # -- tasks --------------------------------------------------------------------------------------------------------------------
    def manager():
        return state.tasks()

    def _task_or_404(name: str) -> str:
        try:
            return task_definitions.key_of(name)
        except KeyError as exc:
            raise HTTPException(404, T("unbekannter Task: {0}", name)) from exc

    @app.get("/api/views/tasks")
    async def tasks():
        tm = manager()
        (pairs, problems), freshness = await asyncio.gather(asyncio.to_thread(lambda: (tm.status(), tm.problems())), engine.read("get_data_freshness"))
        freshness = freshness if isinstance(freshness, dict) and freshness.get("ok") is not False else None
        now = datetime.now()
        infos = [info for _task, info in pairs]
        rows = jsonable(vm_tasks.build_task_rows(infos, freshness, now, str(tm.root / "logs")))
        for row, (task, _info) in zip(rows, pairs):  # the VIPER definition next to what the scheduler has
            row.update(key=task.key, times=list(task.times), day=task.day, enabled=task.enabled, schedule=task_definitions.schedule_text(task))
        etf_rows, etf_levels = vm_tasks.build_etf_rows(freshness, now)
        runs = []
        by_name = {t.name: t for t in infos}
        for name, watch in list(state.task_watches.items()):
            text, level, finished = vm_tasks.run_progress(watch, by_name.get(name), now)
            runs.append({"name": name, "text": text, "level": level, "finished": finished})
            if finished:
                del state.task_watches[name]
        return {"rows": rows, "summary": vm_tasks.summarize(vm_tasks.build_task_rows(infos, freshness, now), freshness is not None),
                "etf": {"headers": texts(vm_tasks.ETF_HEADERS), "rows": etf_rows, "levels": etf_levels}, "runs": runs, "refreshed": vm_portfolio.fmt_time(now),
                "poll_s": TASK_POLL_HINT_S, "backend": T(tm.backend.title), "problems": problems, "deleted": tm.store().deleted(), "days": list(task_definitions.DAYS)}

    @app.post("/api/tasks/deploy")
    async def task_deploy():
        """Bring the scheduler of the operating system to the VIPER definitions (idempotent)."""
        try:
            done = await asyncio.to_thread(manager().deploy)
        except RuntimeError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "results": [{"name": n, "result": r} for n, r in done],
                "message": ", ".join(f"{n}: {r}" for n, r in done if r != T("unverändert")) or T("Alle Tasks entsprechen der VIPER-Definition.")}

    @app.post("/api/tasks/{name}/edit")
    async def task_edit(name: str, request: Request):
        """Change the VIPER definition (``times``, ``day``, ``enabled``) and deploy the task."""
        key = _task_or_404(name)
        body = await request.json()
        times = body.get("times")
        if isinstance(times, str):
            times = times.split(",")
        try:
            task, result = await asyncio.to_thread(manager().edit, key, times, body.get("day"), body.get("enabled"))
        except (KeyError, ValueError, RuntimeError) as exc:
            return {"ok": False, "message": str(exc.args[0] if isinstance(exc, KeyError) and exc.args else exc)}
        return {"ok": True, "message": f"{task.name}: {task_definitions.schedule_text(task)}, {T("aktiv") if task.enabled else T("inaktiv")} – {result}"}

    @app.post("/api/tasks/{name}/delete")
    async def task_delete(name: str):
        key = _task_or_404(name)
        try:
            result = await asyncio.to_thread(manager().delete, key)
        except RuntimeError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "message": T("{0}{1}: {2} (wiederherstellen mit „Wiederherstellen“ oder viper-ai tasks restore {3})", task_definitions.PREFIX, key, result, key)}

    @app.post("/api/tasks/{name}/restore")
    async def task_restore(name: str):
        key = _task_or_404(name)
        try:
            result = await asyncio.to_thread(manager().restore, key)
        except RuntimeError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "message": f"{task_definitions.PREFIX}{key}: Standarddefinition – {result}"}

    @app.post("/api/tasks/{name}/run")
    async def task_run(name: str):
        """"Jetzt ausführen": starts the deployed task through the scheduler (never the script behind it); a task already followed is not started twice."""
        key = _task_or_404(name)
        sched = manager().prefix + key
        if sched in state.task_watches:
            return {"ok": False, "message": T("Dieser Task läuft oder startet gerade – kein zweiter Start.")}
        state.task_watches[sched] = vm_tasks.RunWatch(sched, datetime.now())
        try:
            started, message = await asyncio.to_thread(manager().run, key)
        except RuntimeError as exc:  # the error message of the scheduler backend (PowerShell / systemctl), worded for the page
            started, message = False, T("Start fehlgeschlagen: {0}", exc)
        except Exception:  # noqa: BLE001 - anything else (timeout, missing PowerShell, ...) can carry the command line: details to web.log only
            LOG.exception("starting the task %s failed", sched)
            started, message = False, T("Start fehlgeschlagen (Details in web.log)")
        if not started:
            state.task_watches.pop(sched, None)
            return {"ok": False, "message": message}
        state.task_watches[sched].started = datetime.now()
        return {"ok": True, "message": message}

    @app.get("/api/tasks/{name}/log")
    async def task_log(name: str):
        key = _task_or_404(name)
        tail = await asyncio.to_thread(manager().tail, key)
        return {"name": name, **asdict(tail)}

    # -- transaction import -------------------------------------------------------------------------------------------------------
    @app.post("/api/import/upload")
    async def import_upload(request: Request, name: str = "export.csv"):
        """Stores the chosen export file in the settings folder and answers its id; the check reads it from there (the tools take a local path)."""
        body = await request.body()
        if not body or len(body) > MAX_UPLOAD_BYTES:
            raise HTTPException(422, T("leere oder zu große Datei"))
        folder = settings_mod.app_dir() / IMPORT_DIR_NAME
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.csv"):  # earlier uploads and their normalized copies
            if time.time() - old.stat().st_mtime > UPLOAD_KEEP_S:
                old.unlink(missing_ok=True)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", ntpath.basename(name))[-80:] or "export.csv"
        file_id = f"{uuid.uuid4().hex[:12]}-{safe if safe.lower().endswith('.csv') else safe + '.csv'}"
        (folder / file_id).write_bytes(body)
        return {"file_id": file_id, "size": len(body)}

    def upload_path(file_id: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{12}-[A-Za-z0-9._-]+", file_id or ""):
            raise HTTPException(422, T("ungültige Datei-Kennung"))
        path = settings_mod.app_dir() / IMPORT_DIR_NAME / file_id
        if not path.is_file():
            raise HTTPException(404, T("Datei nicht mehr vorhanden; bitte erneut wählen"))
        return str(path)

    def import_arguments(body: dict) -> dict:
        return vm_import.request_arguments(upload_path(str(body.get("file_id"))), str(body.get("format_text") or "Parqet-Export"), bool(body.get("create_securities")),
                                           bool(body.get("include_historical")), body.get("strategies") or {}, body.get("aliases") or {}, body.get("removals") or [],
                                           body.get("portfolio_id"))

    @app.post("/api/import/check")
    async def import_check(request: Request):
        ok, data, message = await act("check_transaction_import", import_arguments(await request.json()))
        return jsonable(vm_import.build(ok, data, message))

    @app.post("/api/import/run")
    async def import_run(request: Request):
        body = await request.json()
        token = str(body.get("plan_token") or "")
        if not token:
            raise HTTPException(422, T("Kein Prüfergebnis: zuerst prüfen"))
        ok, data, message = await act("import_transactions", {**import_arguments(body), "plan_token": token})
        return jsonable(vm_import.build(ok, data, message))

    @app.get("/api/import/options")
    async def import_options():
        return {"formats": list(vm_import.FORMATS), "strategies": list(vm_import.STRATEGY_CHOICES), "aliases": list(vm_import.ALIAS_CHOICES),
                "headers": {"securities": texts(vm_import.SECURITY_HEADERS), "masterdata": texts(vm_import.MASTERDATA_HEADERS), "positions": texts(vm_import.POSITION_HEADERS),
                            "problems": texts(vm_import.PROBLEM_HEADERS), "open_items": texts(vm_import.OPEN_HEADERS), "differences": texts(vm_import.DIFFERENCE_HEADERS)},
                "strategy_values": {k: v for k, v in vm_import.STRATEGY_CHOICES.items()}, "alias_values": {k: v for k, v in vm_import.ALIAS_CHOICES.items()}}

    # -- universal CSV import (v1.10.0 DM05): mapping and normalisation in front of the canonical import (check and run above) -------------
    def profiles_path():
        return settings_mod.app_dir() / "import-profiles.json"

    def universal():
        return engine.module("universal_import")

    def upload_bytes(body: dict) -> bytes:
        return Path(upload_path(str(body.get("file_id")))).read_bytes()

    @app.post("/api/import/universal/analyse")
    async def universal_analyse(request: Request):
        """Format, sample rows, proposed or given mapping and the open decisions of an uploaded file (nothing is written)."""
        body = await request.json()
        module = universal()
        mapping = body.get("mapping") or module.load_profiles(profiles_path()).get(str(body.get("profile") or ""))
        info = await asyncio.to_thread(module.analyse, upload_bytes(body), mapping)
        info.pop("rows")
        return jsonable({**info, "roles": module.ROLES, "number_roles": list(module.NUMBER_ROLES), "types": module.TYPE_TEXT,
                         "encodings": module.ENCODINGS, "delimiters": module.DELIMITERS, "date_formats": module.DATE_FORMATS,
                         "number_styles": module.NUMBER_STYLES, "fx_directions": module.FX_DIRECTIONS, "profiles": sorted(module.load_profiles(profiles_path()))})

    @app.post("/api/import/universal/normalize")
    async def universal_normalize(request: Request):
        """Every row as canonical values or why not; without open decisions the valid rows become a canonical file for the check above (its
        ``file_id``).  The depot is always named explicitly; rows of another depot are left for an import with that depot."""
        body = await request.json()
        try:
            portfolio_id = int(body.get("portfolio_id"))
        except (TypeError, ValueError):
            raise ValueError(T("Kein Depot gewählt: der universelle Import bucht immer in genau ein Depot")) from None
        module = universal()
        raw = upload_bytes(body)
        result = await engine.with_readonly(lambda conn: module.normalize(raw, body.get("mapping") or {}, conn, portfolio_id))
        file_id = None
        if result["canonical"]:
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(body.get("file_id")))[13:60]
            file_id = f"{uuid.uuid4().hex[:12]}-viper-{safe.removesuffix('.csv')}.csv"
            (settings_mod.app_dir() / IMPORT_DIR_NAME / file_id).write_text(module.canonical_csv(result["canonical"]), encoding="utf-8", newline="")
        result.pop("canonical")
        return jsonable({**result, "canonical_file_id": file_id})

    @app.get("/api/import/profiles")
    async def import_profiles():
        return {"profiles": universal().load_profiles(profiles_path())}

    @app.post("/api/import/profiles")
    async def import_profile_save(request: Request):
        body = await request.json()
        return {"profiles": universal().save_profile(profiles_path(), str(body.get("name") or ""), body.get("mapping") or {})}

    @app.delete("/api/import/profiles/{name}")
    async def import_profile_delete(name: str):
        return {"profiles": universal().delete_profile(profiles_path(), name)}

    @app.get("/api/import/template")
    async def import_template():
        return Response(universal().template_csv(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="viper-vorlage.csv"'})

    # -- settings and diagnostics -------------------------------------------------------------------------------------------------
    @app.get("/api/settings")
    async def get_settings():
        return {"settings": asdict(state.settings), "path": str(state.settings_path or settings_mod.settings_path()), "warnings": state.warnings}

    @app.post("/api/settings")
    async def save_settings(request: Request):
        """Only the fields the web uses; the GUI fields (MCP paths, window) stay as they are."""
        body = await request.json()
        editable = ("llm_provider", "ollama_base_url", "ollama_model", "basalt_base_url", "basalt_model", "openai_base_url", "openai_model", "anthropic_model",
                    "trading_db_path", "think_enabled", "refresh_interval_s", "language")
        values = {k: body[k] for k in editable if k in body}
        problems = {k: p for k, v in values.items() if (p := settings_mod.validate_edit(k, v))}
        if problems:
            raise HTTPException(422, "; ".join(f"{k}: {p}" for k, p in problems.items()))
        new = replace(state.settings, **values)
        settings_mod.save_settings(new, state.settings_path)
        db_changed = new.trading_db_path != state.settings.trading_db_path
        state.settings = new
        i18n.set_language(new.language)
        return {"saved": True, "restart_needed": db_changed}

    # -- language model providers (PR02): keys outside settings.json, the model list of the chosen provider, an explicit connection test -------
    @app.get("/api/providers")
    async def providers():
        """The key status of every provider that needs one: local files only, answers at once whatever the provider's state."""
        from .deps import credentials

        return {"keys": [credentials.status(p) for p in credentials.PROVIDERS]}

    @app.get("/api/providers/models")
    async def provider_models(provider: Optional[str] = None):
        """The model list of ``provider`` (or the configured one), loaded on its own so that an unreachable provider delays nothing else."""
        from .deps import llm_client

        chosen = provider if provider in llm_client.PROVIDERS else llm_client.provider(state.settings)
        listing = await asyncio.to_thread(llm_client.models, replace(state.settings, llm_provider=chosen))
        return {"provider": chosen, **listing}

    @app.post("/api/providers/key")
    async def providers_key(request: Request):
        """Store, change or remove the key of one provider; an empty ``key`` removes it.  The environment is never changed."""
        from .deps import credentials, llm_client

        body = await request.json()
        name = str(body.get("provider") or "")
        if name not in credentials.PROVIDERS:
            raise ValueError(T("Unbekannter KI-Anbieter: {0}", name))
        key = str(body.get("key") or "")
        if key and len(key) < 8:
            raise ValueError(T("Der API-Schlüssel ist zu kurz – bitte den vollständigen Schlüssel einfügen"))
        removed = credentials.remove_key(name) if not key.strip() else False
        if key.strip():
            credentials.set_key(name, key)
        state.forget()
        return {"saved": True, "removed": removed, "status": credentials.status(name),
                "note": T("Der Schlüssel aus der Umgebungsvariable {0} wird weiterhin bevorzugt verwendet.", llm_client.KEY_ENV[name])
                if os.environ.get(llm_client.KEY_ENV[name]) else None}

    @app.post("/api/providers/test")
    async def providers_test(request: Request):
        """``Verbindung testen``: the provider in four separate steps – key, reachability, model list, one short inference – so the message says which one failed."""
        from .deps import llm_client

        body = await request.json()
        name = str(body.get("provider") or "")
        if name not in llm_client.PROVIDERS:
            raise ValueError(T("Unbekannter KI-Anbieter: {0}", name))
        model_name = str(body.get("model") or "").strip()
        probe = replace(state.settings, llm_provider=name, **{f"{name}_model": model_name} if model_name else {})
        steps = await asyncio.to_thread(llm_client.test_connection, probe, model_name or None)
        return {"provider": name, "steps": steps, "ok": all(s["ok"] for s in steps)}

    # -- cash and stock splits (v1.10.0 DM02): Manage-TradingCapitalState.record_cash / Manage-TradingCorporateActions.split_and_rebuild ----------
    def write(run) -> Any:
        """``run(conn)`` on a short write connection (autocommit; the module runs its own transaction), closed in every case."""
        conn = engine.connect_write()
        conn.isolation_level = None
        try:
            return run(conn)
        finally:
            conn.close()

    @app.get("/api/capital-state")
    async def capital_state_view(as_of: Optional[str] = None):
        """The cash of the depot chosen in the header, or the total of all active depots (``capital_state.resolve_capital_state``)."""
        day = as_of or datetime.now().date().isoformat()
        portfolio_id = PORTFOLIO.get()

        def run(conn):
            context = engine.module("capital_state").resolve_capital_state(conn, day, portfolio_id=portfolio_id)
            return {**jsonable(asdict(context)), "portfolio_id": portfolio_id, "portfolio": engine.module("portfolio_scope").label(conn, portfolio_id)}
        return await engine.with_readonly(run)

    @app.post("/api/capital-state")
    async def capital_state_record(request: Request):
        """A new cash balance or a deposit / withdrawal of the depot chosen in the header; ``save`` false = preview, nothing is written.  The total of
        all depots is refused instead of writing to a default depot."""
        body = await request.json()
        portfolio_id = PORTFOLIO.get()
        if portfolio_id is None:
            raise ValueError(T("Kein Depot gewählt: den Cash oben für genau ein Depot erfassen (die Gesamtsicht ist nicht speicherbar)"))
        mode = str(body.get("mode") or "set")
        if mode not in ("set", "deposit", "withdrawal"):
            raise ValueError(T("Unbekannte Art: {0}", mode))
        amount = _amount(body, "amount")
        if mode != "set" and (amount is None or amount <= 0):
            raise ValueError(T("Betrag der Ein-/Auszahlung fehlt oder ist nicht größer als 0"))
        save = body.get("save") is True
        manage = engine.module("Manage-TradingCapitalState")
        arguments = {"as_of": str(body.get("as_of") or datetime.now().date().isoformat()), "portfolio_id": portfolio_id, "notes": body.get("notes") or None,
                     "write": save}
        if mode == "set":
            arguments.update(cash_available=_amount(body, "cash_available"), buying_power=_amount(body, "buying_power"))
        else:
            arguments["change"] = amount if mode == "deposit" else -amount
        try:
            result = await asyncio.to_thread(write, lambda conn: manage.record_cash(conn, **arguments))
        except manage.CapitalStateSchemaError as exc:
            raise ValueError(str(exc)) from exc
        if save:
            state.forget()
        return jsonable({"ok": True, **result})

    @app.get("/api/corporate-actions/{security_id}")
    async def corporate_actions_list(security_id: int):
        """The corporate actions of a security and its holding in every depot."""
        manage = engine.module("Manage-TradingCorporateActions")
        return await engine.with_readonly(lambda conn: {**manage.list_corporate_actions(conn, security_id=security_id),
                                                        "positions": manage.depot_positions(conn, security_id)})

    @app.post("/api/corporate-actions/split")
    async def corporate_actions_split(request: Request):
        """A stock split with the rebuild of every position of the security in one transaction; ``save`` false = the same on a copy (preview)."""
        body = await request.json()
        try:
            security_id = int(body.get("security_id"))
        except (TypeError, ValueError):
            raise ValueError(T("Wertpapier fehlt")) from None
        manage = engine.module("Manage-TradingCorporateActions")
        arguments = {"security_id": security_id, "effective_date": str(body.get("effective_date") or ""),
                     "ratio_numerator": _amount(body, "ratio_numerator"), "ratio_denominator": _amount(body, "ratio_denominator"),
                     "source": str(body.get("source") or "manuell"), "source_reference": body.get("source_reference") or None,
                     "notes": body.get("notes") or None, "write": body.get("save") is True}
        result = await asyncio.to_thread(write, lambda conn: manage.split_and_rebuild(conn, **arguments))
        if arguments["write"]:
            state.forget()
        return jsonable({"ok": True, **result})

    @app.post("/api/reconciliation")
    async def broker_reconciliation(request: Request):
        """The broker statement of the depot chosen in the header against VIPER-AI's positions and cash (v1.10.0 DM06); read only."""
        body = await request.json()
        portfolio_id = PORTFOLIO.get()
        if portfolio_id is None:
            raise ValueError(T("Kein Depot gewählt: der Abgleich gilt immer genau einem Depot (oben wählen)"))
        module = engine.module("broker_reconciliation")
        return jsonable(await engine.with_readonly(lambda conn: module.reconcile(conn, portfolio_id, list(body.get("positions") or []),
                                                                                cash=body.get("cash"), as_of=body.get("as_of") or None)))

    @app.get("/api/diagnostics")
    async def diagnostics():
        from .deps import credentials, llm_client

        s = state.settings
        db = await engine.read("database_status")
        ollama = await asyncio.to_thread(llm_client.check, s)
        who, model = llm_client.label(s), llm_client.model(s)
        names = sorted(n for n in dir(engine.tools) if not n.startswith("_") and callable(getattr(engine.tools, n)) and n != "Valves")
        return {
            "rows": [
                [T("Datenbank"), engine.db_path], [T("Datenbank-Status"), "OK" if _ok(db) else T("Fehler: {0}", _message(db))],
                [T("Log-Ordner der Tasks"), str(state.tasks().root / "logs")], [T("Task-Definitionen"), str(state.tasks().store_path)], [T("Einstellungen"), str(state.settings_path or settings_mod.settings_path())],
                [T("Engine-Ordner"), str(engine.tools._runtime_tools_directory())], [T("KI-Anbieter"), who], [f"{who}-URL", llm_client.base_url(s)], [T("{0}-Modell", who), model],
                *([[T("{0}-API-Schlüssel ({1})", who, llm_client.KEY_ENV[p]),
                    {"environment": T("aus der Umgebungsvariable"), "stored": T("hinterlegt")}.get(credentials.credential(p)[1], T("nicht gesetzt"))]]
                  if (p := llm_client.provider(s)) in llm_client.KEY_ENV else []),
                [T("{0} erreichbar", who), T("Ja") if ollama.reachable else T("Nein ({0})", ollama.error)], [T("{0}-Version", who), ollama.version or "—"],
                [T("Gewähltes Modell vorhanden"), (T("Ja") if ollama.has_model(model) else T("Nein")) if ollama.reachable else "—"],
            ],
            "models": list(ollama.models) if ollama.reachable else [],
            "tools": [[n, tool_policy.classify(n), "erlaubt" if engine.allowed(n) else "gesperrt"] for n in names],
            "warnings": state.warnings,
        }

