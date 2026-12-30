# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""FastAPI application of the web front end: JSON under ``/api``, the static page under ``/``.

Every figure comes from the engine (``engine.Engine``); the endpoints only pick the tool, pass the arguments and serialise.  The server listens on
127.0.0.1 only.  Every request needs the ``Host`` ``127.0.0.1:<port>`` or ``localhost:<port>`` of this server, and a write (every method but
``GET``/``HEAD``/``OPTIONS``) also, when the browser sends one, the matching ``Origin`` ``http://127.0.0.1:<port>`` / ``http://localhost:<port>``; anything else gets
403.  So neither a foreign web site in the browser nor a DNS-rebinding name can read the portfolio or trigger an action.  There is no login: the protection is
the local binding plus this check.

The web starts no job on its own: the scheduled jobs are Windows scheduled tasks, the Tasks page only shows them and starts one on an explicit click.
"""

from __future__ import annotations

import asyncio
import json
import logging
import signal
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .deps import llm_client
from .deps import portfolio as vm_portfolio
from .deps import risk as vm_risk
from .deps import i18n
from .deps import settings as settings_mod
from . import pages, reasoning
from .chat import ChatSession
from .engine import PORTFOLIO, Engine, ToolNotAllowed
from .views import jsonable
from viper_ai.shared.i18n import T

STATIC = Path(__file__).resolve().parent / "static"
# The user handbook (docs/handbook of the repository; viper_ai/handbook in an installation): the same Markdown files in both places.
HANDBOOK = next((p for p in (Path(__file__).resolve().parent.parent / "handbook", Path(__file__).resolve().parent.parent / "docs" / "handbook") if (p / "de" / "README.md").is_file()),
                Path(__file__).resolve().parent.parent / "docs" / "handbook")
ORCHESTRATOR_TTL_S = 60  # the orchestrator takes seconds; pages opened within this time share one result (refresh=true forces a new run)
LOG = logging.getLogger(__name__)  # without a configured handler: stderr, i.e. the console or web.log
OLLAMA_STATUS_TIMEOUT_S = 1.5  # the header check of the language model must not hold back the status line; details stay on the settings page


def version() -> str:
    try:
        from viper_ai import __version__
    except ImportError:  # repository checkout without the package
        return "dev"
    return str(__version__)


def private_files_warning(state) -> list[str]:
    """A repository checkout reads the private files (``*_local.json``) next to its code, a pip installation those of the runtime root.  When a checkout
    serves the database of the runtime root but lacks private files the root has, its ETF and sector figures are not those of the installation (the ETF
    data stand then reads as missing): say so instead of showing it silently."""
    paths = state.engine.module("runtime_paths")
    if paths.is_installed_package():
        return []
    try:
        root_universe = paths.trading_root() / "app" / "universe"
    except ValueError:
        return []
    missing = sorted(p.name for p in root_universe.glob("*_local.json") if not (paths.private_universe_dir() / p.name).is_file())
    if not missing:
        return []
    return [T("Repository-Checkout: private Dateien werden aus {0} gelesen; dort fehlen {1} (vorhanden in {2}). ETF- und Sektorwerte entsprechen nicht der Installation.", paths.private_universe_dir(), ', '.join(missing), root_universe)]


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def as_json(obj: Any, status: int = 200) -> Response:
    return Response(dumps(obj), status_code=status, media_type="application/json")


class State:
    def __init__(self, db_path: Optional[str] = None, settings_path: Optional[Path] = None):
        self.settings_path = settings_path
        loaded = settings_mod.load_settings(settings_path)
        self.settings, self.warnings = loaded.settings, list(loaded.warnings)
        i18n.set_language(self.settings.language)
        self.engine = Engine(db_path or self.settings.trading_db_path)
        self._orchestrator: dict[Any, tuple[float, Any]] = {}  # per portfolio context
        self.task_watches: dict = {}  # scheduled tasks started from the Tasks page, followed until the scheduler reports their end
        self.chat = ChatSession(self)
        self._tasks = None

    def tasks(self):
        """The task management of this installation (``viper_ai.tasks``); created on first use."""
        if self._tasks is None:
            from .deps import task_manager

            self._tasks = task_manager.TaskManager()
        return self._tasks

    async def orchestrator(self, refresh: bool = False) -> Any:
        """The orchestrator result of the request's portfolio context (cached per context)."""
        key = PORTFOLIO.get()
        cached = self._orchestrator.get(key)
        if refresh or cached is None or time.monotonic() - cached[0] > ORCHESTRATOR_TTL_S:
            cached = self._orchestrator[key] = (time.monotonic(), await self.engine.read("run_trading_orchestrator", include_external_funding=True))  # the pages follow the standing setting
        return cached[1]

    def forget(self) -> None:
        """After a write the cached orchestrator results are stale."""
        self._orchestrator = {}


async def ollama_status(settings) -> dict:
    """A real check of the configured language model (``llm_client.check``, the check of the diagnostics) with a short timeout.  Only chat and
    reasoning need it, so a failure is reported here and nothing else waits for it.  The key stays ``ollama`` for the page."""
    from .deps import ollama_client

    try:
        result = await asyncio.wait_for(asyncio.to_thread(llm_client.check, settings, OLLAMA_STATUS_TIMEOUT_S),
                                        OLLAMA_STATUS_TIMEOUT_S * 2)
    except asyncio.TimeoutError:
        result = ollama_client.OllamaStatus(False, error=T("keine Antwort"))
    name = llm_client.model(settings)
    model = result.reachable and result.has_model(name)
    error = result.error if not result.reachable else "" if model else T("Modell {0} nicht vorhanden", name)
    return {"ok": bool(model), "reachable": result.reachable, "version": result.version, "model": name, "error": error,
            "provider": llm_client.provider(settings), "label": llm_client.label(settings)}


PORTFOLIO_HEADER = "X-Viper-Portfolio"


def parse_portfolio(value: Optional[str]) -> Optional[int]:
    """The header value: a portfolio id, or empty / ``all`` for the total."""
    text = (value or "").strip().lower()
    if text in ("", "all", "total", "gesamt"):
        return None
    number = int(text)
    if number <= 0:
        raise ValueError(text)
    return number


LOCAL_HOSTS = ("127.0.0.1", "localhost")
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def local_request_allowed(method: str, host: Optional[str], origin: Optional[str], port: Optional[int]) -> bool:
    """Whether a request may pass: every request only with ``Host`` = ``127.0.0.1:<port>`` / ``localhost:<port>`` of this server (a DNS-rebinding name
    must not read either); a write also needs an ``Origin`` (when sent) of ``http://`` with one of these two hosts and the same port.  ``port`` is the
    port the server listens on (``None``: taken from ``Host``)."""
    name, _, given = (host or "").strip().lower().rpartition(":")
    if name not in LOCAL_HOSTS or not given.isdigit() or (port is not None and int(given) != port):
        return False
    return method.upper() in SAFE_METHODS or origin is None or origin.strip().lower() in {f"http://{h}:{given}" for h in LOCAL_HOSTS}


def create_app(db_path: Optional[str] = None, settings_path: Optional[Path] = None) -> FastAPI:
    state = State(db_path, settings_path)

    app = FastAPI(title="VIPER-AI", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.viper = state

    @app.middleware("http")
    async def local_requests_only(request: Request, call_next):
        server = request.scope.get("server")
        port = server[1] if server and len(server) > 1 and server[1] else None
        if not local_request_allowed(request.method, request.headers.get("host"), request.headers.get("origin"), port):
            return JSONResponse({"ok": False, "error": "FOREIGN_ORIGIN"}, status_code=403)
        try:  # the depot chosen in the header of the page: the portfolio context of every read of this request (none = the total)
            PORTFOLIO.set(parse_portfolio(request.headers.get(PORTFOLIO_HEADER) or request.query_params.get("portfolio")))
        except ValueError:
            return JSONResponse({"ok": False, "error": "INVALID_PORTFOLIO"}, status_code=400)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-cache"  # an updated installation is seen at the next page load
        return response

    @app.exception_handler(ToolNotAllowed)
    async def not_allowed(_request: Request, exc: ToolNotAllowed):
        return JSONResponse({"ok": False, "error": "TOOL_NOT_ALLOWED", "tool": str(exc)}, status_code=403)

    @app.exception_handler(ValueError)
    async def invalid(_request: Request, exc: ValueError):  # e.g. an unknown or deleted portfolio of the header
        return JSONResponse({"ok": False, "error": "INVALID_REQUEST", "message": str(exc)}, status_code=422)

    @app.exception_handler(FileNotFoundError)
    async def missing(_request: Request, exc: FileNotFoundError):
        if exc.errno is not None:  # raised by the operating system (open, stat, ...): its text names an internal path, so it goes to the log only
            LOG.warning("file not found: %s", exc)
            return JSONResponse({"ok": False, "error": "NOT_FOUND", "message": T("Eine benötigte Datei fehlt (Details in web.log)")}, status_code=503)
        return JSONResponse({"ok": False, "error": "NOT_FOUND", "message": str(exc)}, status_code=503)  # VIPER's own message, e.g. the missing database

    # -- status ---------------------------------------------------------------------------------------------------------------------
    @app.get("/api/status")
    async def status():
        db, ollama = await asyncio.gather(state.engine.read("database_status"), ollama_status(state.settings))
        return as_json({"version": version(), "database": db, "ollama": ollama, "db_path": state.engine.db_path,
                        "warnings": state.warnings + [w for w in settings_mod.runtime_warnings(state.settings) if "MCP-Server" not in w] + private_files_warning(state)})

    @app.post("/api/shutdown")
    async def shutdown():
        """Stop this server (``viper-ai stop``, the installer before an update): the same graceful shutdown as Ctrl+C.  A write, so local requests only."""
        asyncio.get_running_loop().call_later(0.3, signal.raise_signal, signal.SIGINT)
        return {"ok": True, "stopping": True}

    # -- portfolio (engine module portfolio_history) -----------------------------------------------------------------------------------
    @app.get("/api/portfolio")
    async def portfolio():
        return as_json(await state.engine.history("holdings"))

    @app.get("/api/portfolio/history")
    async def portfolio_history():
        return as_json(await state.engine.history("portfolio_history"))

    # -- portfolios (depots): the header switcher and the management of the settings page ------------------------------------------------
    def portfolio_list() -> dict:
        conn = state.engine.connect_readonly(None)
        try:
            scope = state.engine.module("portfolio_scope")
            return {"available": scope.available(conn), "portfolios": scope.list_portfolios(conn), "current": PORTFOLIO.get(),
                    "total_label": T(scope.TOTAL_LABEL)}
        finally:
            conn.close()

    def portfolio_write(operation: str, *args: Any, **kwargs: Any) -> Any:
        conn = state.engine.connect_write()
        try:
            return getattr(state.engine.module("portfolio_scope"), operation)(conn, *args, **kwargs)
        finally:
            conn.close()

    @app.get("/api/portfolios")
    async def portfolios():
        return as_json(await asyncio.to_thread(portfolio_list))

    @app.post("/api/portfolios")
    async def portfolio_create(request: Request):
        body = await _arguments(request)
        try:
            created = await asyncio.to_thread(portfolio_write, "create_portfolio", body.get("name"), body.get("description"))
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True, "portfolio": created})

    @app.post("/api/portfolios/{portfolio_id}")
    async def portfolio_update(portfolio_id: int, request: Request):
        body = await _arguments(request)
        try:
            updated = await asyncio.to_thread(lambda: portfolio_write("update_portfolio", portfolio_id, name=body.get("name"), description=body.get("description"),
                                                                     active=None if body.get("active") is None else bool(body.get("active"))))
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True, "portfolio": updated})

    @app.post("/api/portfolios/{portfolio_id}/delete")
    async def portfolio_delete(portfolio_id: int):
        try:
            await asyncio.to_thread(portfolio_write, "delete_portfolio", portfolio_id)
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True})

    # -- depot strategy (v1.8.0, engine module depot_strategy): read in the request's context, write one depot ----------------------------------
    def strategy_read(conformity: bool) -> dict:
        def run(conn):
            module = state.engine.module("depot_strategy")
            out = {"strategy": module.describe(conn), "fields": list(module.known_fields())}
            if conformity:
                out["conformity"] = module.conformity(conn)
            return out
        conn = state.engine.connect_readonly()
        try:
            return run(conn)
        finally:
            conn.close()

    @app.get("/api/benchmark")
    async def comparison(period: str = "1J", start: str | None = None, end: str | None = None,
                         benchmark: str | None = None):
        """``benchmark`` is the id of a named benchmark compared for this request only: no assignment is written."""
        module = state.engine.module("benchmarking")
        definition_id = int(benchmark) if benchmark and benchmark.strip().isdigit() else None
        try:
            return as_json(await state.engine.with_readonly(
                lambda conn: module.compare(conn, period, start, end, detail=True, definition_id=definition_id)))
        except ValueError as exc:
            return as_json({"message": str(exc)}, 422)

    @app.get("/api/benchmarks")
    async def benchmarks():
        return as_json(await state.engine.with_readonly(state.engine.module("benchmarking").configuration))

    @app.post("/api/benchmarks")
    async def benchmark_save(request: Request):
        body = await _arguments(request)
        module = state.engine.module("benchmarking")
        portfolio_id = PORTFOLIO.get()

        def write():
            conn = state.engine.connect_write()
            try:
                return module.save(conn, portfolio_id, body.get("since"), body.get("components"))
            finally:
                conn.close()

        try:
            result = await asyncio.to_thread(write)
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True, "history": result})

    @app.post("/api/benchmark-definitions")
    async def benchmark_definition_create(request: Request):
        """Name a benchmark (single index, single ETF or a weighted combination). Depot assignments stay untouched."""
        body = await _arguments(request)
        module = state.engine.module("benchmarking")

        def write():
            conn = state.engine.connect_write()
            try:
                return module.create_definition(conn, body.get("name"), body.get("components"),
                                                bool(body.get("substitute")))
            finally:
                conn.close()

        try:
            return as_json({"ok": True, "definition": await asyncio.to_thread(write)})
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)

    @app.put("/api/benchmark-definitions/{definition_id}")
    async def benchmark_definition_update(definition_id: int, request: Request):
        body = await _arguments(request)
        module = state.engine.module("benchmarking")

        def write():
            conn = state.engine.connect_write()
            try:
                return module.update_definition(conn, definition_id, body.get("name"), body.get("components"))
            finally:
                conn.close()

        try:
            return as_json({"ok": True, "definition": await asyncio.to_thread(write)})
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)

    @app.delete("/api/benchmark-definitions/{definition_id}")
    async def benchmark_definition_delete(definition_id: int):
        """Removes the named benchmark and its standard pointer; stored depot assignments and their history stay."""
        module = state.engine.module("benchmarking")

        def write():
            conn = state.engine.connect_write()
            try:
                module.delete_definition(conn, definition_id)
            finally:
                conn.close()

        try:
            await asyncio.to_thread(write)
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True})

    @app.delete("/api/benchmark-assignments")
    async def benchmark_assignment_delete(request: Request):
        """Deletes one dated assignment of the chosen depot; the remaining ones keep their dates and components."""
        body = await _arguments(request)
        module = state.engine.module("benchmarking")
        portfolio_id = PORTFOLIO.get()

        def write():
            conn = state.engine.connect_write()
            try:
                module.delete_assignment(conn, portfolio_id, body.get("since"))
            finally:
                conn.close()

        try:
            await asyncio.to_thread(write)
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True})

    @app.post("/api/benchmark-default")
    async def benchmark_default_set(request: Request):
        """The standard benchmark of the chosen depot. An existing individual assignment is never overwritten."""
        body = await _arguments(request)
        module = state.engine.module("benchmarking")
        portfolio_id = PORTFOLIO.get()
        definition_id = body.get("benchmark_id")

        def write():
            conn = state.engine.connect_write()
            try:
                if definition_id in (None, "", 0):
                    conn.execute("DELETE FROM benchmark_default WHERE scope=?", (portfolio_id or 0,))
                    conn.commit()
                    return None
                return module.set_default(conn, portfolio_id, definition_id)
            finally:
                conn.close()

        try:
            result = await asyncio.to_thread(write)
        except ValueError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True, "default": result})

    @app.get("/api/depot-strategy")
    async def depot_strategy_get(conformity: bool = True):
        return as_json(await asyncio.to_thread(strategy_read, conformity))

    @app.post("/api/depot-strategy/{portfolio_id}")
    async def depot_strategy_save(portfolio_id: int, request: Request):
        body = await _arguments(request)
        module = state.engine.module("depot_strategy")

        def write():
            conn = state.engine.connect_write()
            conn.isolation_level = None  # the module opens and commits its own transaction
            try:
                return module.reset(conn, portfolio_id) if body.get("reset") else module.save(conn, portfolio_id, dict(body.get("values") or {}))
            finally:
                conn.close()
        try:
            saved = await asyncio.to_thread(write)
        except module.DepotStrategyError as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        state.forget()
        return as_json({"ok": True, "strategy": saved})

    # -- manual transactions (v1.8.0, engine module manual_transactions): preview = the import pipeline on an in-memory copy, save = the same path ------
    async def manual(operation: str, *args: Any, changes: bool = False, **kwargs: Any) -> JSONResponse:
        module = state.engine.module("manual_transactions")

        def run():
            conn = state.engine.connect_write()  # unscoped: the module names its depot explicitly
            conn.isolation_level = None  # the import pipeline and the module run their own transactions
            try:
                return getattr(module, operation)(conn, *args, **kwargs)
            finally:
                conn.close()
        try:
            result = await asyncio.to_thread(run)
        except (module.ManualTransactionError, state.engine.module("transaction_import").TransactionImportError) as exc:
            return as_json({"ok": False, "message": str(exc)}, 422)
        if changes:
            state.forget()
        return as_json({"ok": True, **result} if isinstance(result, dict) else result)

    @app.get("/api/manual-transactions/choices")
    async def manual_choices():
        return await manual("choices")

    @app.post("/api/manual-transactions/preview")
    async def manual_preview(request: Request):
        return await manual("preview", await _arguments(request))

    @app.post("/api/manual-transactions")
    async def manual_create(request: Request):
        return await manual("create", await _arguments(request), changes=True)

    @app.post("/api/manual-transactions/batch")
    async def manual_batch(request: Request):
        """Several entries of the table (v1.10.0 DM04): checked together on a copy; ``save`` books all of them or none."""
        body = await _arguments(request)
        save = body.get("save") is True
        return await manual("batch", list(body.get("rows") or []), dict(body.get("common") or {}), write=save, changes=save)

    @app.get("/api/manual-transactions/{transaction_id}")
    async def manual_form(transaction_id: int):
        return await manual("form_values", transaction_id)

    @app.post("/api/manual-transactions/{transaction_id}")
    async def manual_correct(transaction_id: int, request: Request):
        body = await _arguments(request)
        save = bool(body.pop("save", False))
        return await manual("correct", transaction_id, body, write=save, changes=save)

    @app.post("/api/manual-transactions/{transaction_id}/cancel")
    async def manual_cancel(transaction_id: int, request: Request):
        body = await _arguments(request)
        save = bool(body.get("save"))
        return await manual("cancel", transaction_id, write=save, adjust_cash=bool(body.get("adjust_cash")), changes=save)

    @app.get("/api/transactions")
    async def transactions(security_id: Optional[int] = None, limit: int = 2000):
        return as_json(await state.engine.history("transactions", security_id, limit))

    @app.get("/api/securities/{security_id}/prices")
    async def prices(security_id: int, start: Optional[str] = None):
        try:
            return as_json(await state.engine.history("price_history", security_id, start))
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    # -- facade tools -----------------------------------------------------------------------------------------------------------------
    @app.get("/api/orchestrator")
    async def orchestrator(refresh: bool = False):
        return as_json(await state.orchestrator(refresh))

    @app.post("/api/read/{tool}")
    async def read_tool(tool: str, request: Request):
        """Any READ tool of the facade with its JSON arguments (watchlist, sectors, exposure, freshness, market intelligence, ...)."""
        arguments = await _arguments(request)
        try:
            return as_json(await state.engine.read(tool, **arguments))
        except TypeError as exc:
            raise HTTPException(422, f"invalid arguments for {tool}: {exc}") from exc

    @app.post("/api/action/{tool}")
    async def action(tool: str, request: Request):
        """A GUI action of the facade (explicit button of the page); never a READ tool, never sql_execute."""
        from .deps import tool_policy

        if not tool_policy.is_gui_action(tool):
            raise ToolNotAllowed(tool)
        arguments = await _arguments(request)
        try:
            result = await state.engine.call(tool, **arguments)
        except TypeError as exc:
            raise HTTPException(422, f"invalid arguments for {tool}: {exc}") from exc
        state.forget()
        return as_json(result)

    # -- view models of the desktop GUI (same wording and tables) -------------------------------------------------------------------
    @app.get("/api/views/dashboard")
    async def view_dashboard(refresh: bool = False):
        envelope = await state.orchestrator(refresh)
        db = await state.engine.read("database_status")
        return as_json(jsonable(vm_portfolio.build_dashboard(envelope, db, datetime.now())))

    @app.get("/api/views/monitoring")
    async def view_monitoring():
        """IM06 monitoring cockpit: the seven blocks composed from the monitoring modules (read-only, no LLM run)."""
        return as_json(await state.engine.read("get_monitoring_cockpit"))

    @app.get("/api/views/review")
    async def view_review():
        """IR06 investment review cockpit: the review blocks composed from the existing review results (read-only, no LLM run)."""
        return as_json(await state.engine.read("get_investment_review_cockpit"))

    @app.get("/api/views/risk")
    async def view_risk(scenarios: str = "", presets: str = "", phase_start: str = "", phase_end: str = ""):
        """Risk cockpit: risk profile, stress scenarios (presets and own shocks as JSON) and historical stress phases (presets and one
        free window).  Read-only, simulation only."""
        payload = await state.engine.read("get_risk_scenarios", scenario_names=presets or None, scenarios=scenarios or None,
                                          phase_start=phase_start or None, phase_end=phase_end or None, detail=True)
        return as_json(jsonable(vm_risk.build_risk_view(payload).as_dict()))

    pages.register(app, state)
    reasoning.register(app, state)

    # -- chat (SSE) ---------------------------------------------------------------------------------------------------------------
    @app.post("/api/chat")
    async def chat(request: Request):
        body = await _arguments(request)
        return StreamingResponse(state.chat.stream(str(body.get("text") or "")), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.post("/api/chat/stop")
    async def chat_stop():
        state.chat.cancel()
        return {"ok": True}

    @app.post("/api/chat/reset")
    async def chat_reset():
        return {"ok": state.chat.reset()}

    @app.get("/api/chat/status")
    async def chat_status():
        s = state.settings
        return {"busy": state.chat.busy, "model": llm_client.model(s), "think": s.think_enabled, "turns": sum(1 for m in state.chat.history if m.get("role") == "user"),
                "last_error": state.chat.last_error}

    @app.get("/api/i18n")
    async def texts():
        """The language of the settings and, for English, the table German -> English; read once by every page load (``i18n.js``)."""
        language = i18n.language()
        return {"language": language, "texts": i18n.english() if language == "en" else {}}

    # -- page -------------------------------------------------------------------------------------------------------------------------
    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    if HANDBOOK.is_dir():
        app.mount("/handbook", StaticFiles(directory=HANDBOOK), name="handbook")
    return app


async def _arguments(request: Request) -> dict:
    body = await request.body()
    if not body:
        return {}
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise HTTPException(400, "body is not JSON") from exc
    if not isinstance(data, dict):
        raise HTTPException(400, "body must be a JSON object")
    return data
