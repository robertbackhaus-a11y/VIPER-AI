# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Functional acceptance of the OpenAI and Anthropic adapters (PR04) with simulated provider answers - no network, no cost.

Each test installs a fake ``openai``/``anthropic`` module, so the adapters are exercised exactly as in production (same request bodies,
same stream handling) while the provider's answers are fixed.  The seven acceptance points of PR04 are covered: provider selection and
saving, the model list, model selection, a simple chat answer, a full tool-calling cycle, a structured answer for the reasoning workflow
and a comprehensible error for an invalid configuration.
"""

import os
import sys
import types
import unittest
from dataclasses import dataclass, field
from typing import Optional

from viper_ai.shared.services import credentials, llm_client, settings as settings_mod
from viper_ai.shared.services import tool_loop
from viper_ai.shared.services.ollama_client import CancelToken, OllamaError


# -- the simulated SDKs ------------------------------------------------------------------------------------------
class _Delta:
    def __init__(self, content: str = "", reasoning: str = "", tool_calls: Optional[list] = None):
        self.content, self.reasoning_content, self.tool_calls = content, reasoning, tool_calls or []


class _Choice:
    def __init__(self, delta: _Delta, finish: Optional[str] = None):
        self.delta, self.finish_reason = delta, finish


class _Usage:
    def __init__(self, prompt: int, completion: int):
        self.prompt_tokens, self.completion_tokens = prompt, completion


@dataclass
class _Event:
    choices: list = field(default_factory=list)
    usage: Optional[_Usage] = None


class _OpenAIStream:
    def __init__(self, events: list):
        self._events = events

    def __iter__(self):
        return iter(self._events)

    def close(self):
        pass


class _Completions:
    """One round of streamed events per request; the last round is repeated when the loop asks again."""

    def __init__(self, rounds: list, captured: dict):
        self._rounds, self.captured = rounds, captured

    def create(self, **body):
        self.captured.update(body)
        return _OpenAIStream(self._rounds.pop(0) if len(self._rounds) > 1 else self._rounds[0])


class _Chat:
    def __init__(self, events: list, captured: dict):
        self.completions = _Completions(events, captured)


class _Models:
    def __init__(self, ids: list, error: Optional[Exception] = None):
        self._ids, self._error = ids, error

    def list(self, **_):
        if self._error:
            raise self._error
        return [types.SimpleNamespace(id=i) for i in self._ids]


class _OpenAIClient:
    def __init__(self, ids: list, rounds: list, captured: dict, error: Optional[Exception] = None):
        self.models = _Models(ids, error)
        self.chat = _Chat(rounds, captured)


def _rounds(events: list) -> list:
    """Accept either one round of events or a list of rounds."""
    return events if events and isinstance(events[0], list) else [events]


def install_openai(ids: list, events: list, captured: dict, error: Optional[Exception] = None) -> None:
    module = types.ModuleType("openai")
    module.OpenAI = lambda **kw: _OpenAIClient(ids, _rounds(events), captured, error)
    sys.modules["openai"] = module


class _Block:
    """A content block of the Messages API; a ``tool_use`` block always carries its ``id``."""

    def __init__(self, type_: str, **kw):
        self.type = type_
        self.id = kw.get("id") or ("toolu_01ABC" if type_ == "tool_use" else None)
        self.name = kw.get("name")
        self.input = kw.get("input")
        self.text = kw.get("text")
        self.thinking = kw.get("thinking")

    def model_dump(self, **_):
        return {k: v for k, v in (("type", self.type), ("id", self.id), ("name", self.name), ("input", self.input),
                                  ("text", self.text), ("thinking", self.thinking)) if v is not None}


class _Final:
    def __init__(self, blocks: list, stop: str, prompt: int, completion: int):
        self.content, self.stop_reason = blocks, stop
        self.usage = types.SimpleNamespace(input_tokens=prompt, output_tokens=completion)


class _AnthropicStream:
    def __init__(self, events: list, final: _Final):
        self._events, self._final = events, final

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(self._events)

    def get_final_message(self):
        return self._final


class _BetaMessages:
    """One stream per request; the last one is repeated when the loop asks again."""

    def __init__(self, streams: list):
        self._streams = streams

    def stream(self, **body):
        self.captured = body
        return self._streams.pop(0) if len(self._streams) > 1 else self._streams[0]


class _Beta:
    def __init__(self, streams):
        self.messages = _BetaMessages(streams)


class _AnthropicClient:
    def __init__(self, ids: list, streams: list, error: Optional[Exception] = None):
        self.models = _Models(ids, error)
        self.beta = _Beta(streams)


def install_anthropic(ids: list, stream, error: Optional[Exception] = None) -> None:
    module = types.ModuleType("anthropic")
    module.Anthropic = lambda **kw: _AnthropicClient(ids, stream if isinstance(stream, list) else [stream], error)
    sys.modules["anthropic"] = module


def openai_events(text: str, prompt: int = 10, completion: int = 4) -> list:
    return [_Event(choices=[_Choice(_Delta(content=text))], usage=_Usage(prompt, completion))]


def anthropic_stream(text: str, prompt: int = 10, completion: int = 4) -> _AnthropicStream:
    events = [types.SimpleNamespace(type="content_block_delta", delta=types.SimpleNamespace(type="text_delta", text=text))]
    return _AnthropicStream(events, _Final([_Block("text", text=text)], "end_turn", prompt, completion))


class ProviderTest(unittest.TestCase):
    def setUp(self):
        self._saved = dict(sys.modules)
        self.settings = settings_mod.Settings()
        self._env = {k: os.environ.pop(k, None) for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "BASALT_API_KEY")}
        os.environ["OPENAI_API_KEY"] = "sk-test-openai"
        os.environ["ANTHROPIC_API_KEY"] = "sk-ant-test"

    def tearDown(self):
        for key, value in self._env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        sys.modules.clear()
        sys.modules.update(self._saved)

    # 1 + 2 + 3: provider selection, saving, model list, model selection -------------------------------------------------
    def test_provider_selection_model_list_and_selection(self):
        install_openai(["gpt-4o", "gpt-4o-mini"], openai_events("hi"), {})
        chosen = settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o-mini")
        self.assertEqual(llm_client.provider(chosen), "openai")
        self.assertEqual(llm_client.model(chosen), "gpt-4o-mini")
        listing = llm_client.models(chosen)
        self.assertTrue(listing["reachable"])
        self.assertEqual(listing["models"], ["gpt-4o", "gpt-4o-mini"])
        self.assertIsNone(listing["error"])

        install_anthropic(["claude-sonnet-5", "claude-opus-5"], anthropic_stream("hi"))
        claude = settings_mod.Settings(llm_provider="anthropic", anthropic_model="claude-sonnet-5")
        self.assertEqual(llm_client.models(claude)["models"], ["claude-opus-5", "claude-sonnet-5"])

    # 4: a simple chat answer ---------------------------------------------------------------------------------------------
    def test_simple_chat_answer_openai_and_anthropic(self):
        captured: dict = {}
        install_openai(["gpt-4o"], openai_events("Hallo zurück", 12, 5), captured)
        chunks = list(llm_client.make_client(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
                      .chat_stream("gpt-4o", [{"role": "user", "content": "hi"}]))
        self.assertEqual("".join(c.text for c in chunks if c.kind == "content"), "Hallo zurück")
        self.assertEqual(captured["stream"], True)
        self.assertEqual(captured["stream_options"], {"include_usage": True})
        done = [c for c in chunks if c.kind == "done"][0]
        self.assertEqual((done.stats["prompt_eval_count"], done.stats["eval_count"]), (12, 5))

        install_anthropic(["claude-sonnet-5"], anthropic_stream("Hallo zurück", 12, 5))
        chunks = list(llm_client.make_client(settings_mod.Settings(llm_provider="anthropic", anthropic_model="claude-sonnet-5"))
                      .chat_stream("claude-sonnet-5", [{"role": "user", "content": "hi"}]))
        self.assertEqual("".join(c.text for c in chunks if c.kind == "content"), "Hallo zurück")
        self.assertEqual([c for c in chunks if c.kind == "done"][0].stats["eval_count"], 5)

    # 5: a full tool-calling cycle ---------------------------------------------------------------------------------------
    def test_tool_calling_cycle_openai(self):
        # the SDK delivers tool-call deltas as objects: index, then the name once and the arguments in fragments
        def delta(index, name="", arguments=""):
            return types.SimpleNamespace(index=index, function=types.SimpleNamespace(name=name, arguments=arguments))

        calls = [delta(0, "get_benchmark", '{"symbol": "SA'), delta(1, "get_benchmark", '{"symbol": "LH'),
                 delta(0, "", 'P"}'), delta(1, "", 'A"}')]
        events = [[_Event(choices=[_Choice(_Delta(tool_calls=calls))])],
                  [_Event(choices=[_Choice(_Delta(content="beide notiert"), finish="stop")], usage=_Usage(20, 8))]]
        captured: dict = {}
        install_openai(["gpt-4o"], events, captured)
        client = llm_client.make_client(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        catalog = {"get_benchmark": {"description": "benchmark", "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}}
        seen: list = []

        def call_tool(name, arguments, token):
            seen.append((name, arguments))
            return types.SimpleNamespace(ok=True, tool_ok=True, message="ok", kind="OK", error=None,
                                         data={"symbol": arguments["symbol"], "price": 100})

        loop = tool_loop.ToolLoop(client, catalog, call_tool, "gpt-4o", provider_label="OpenAI")
        result = loop.run([], "Kurse bitte", lambda e: None, CancelToken())
        self.assertEqual(result.outcome, "done")
        self.assertEqual(seen, [("get_benchmark", {"symbol": "SAP"}), ("get_benchmark", {"symbol": "LHA"})])
        self.assertIn(result.rounds, (1, 2))
        self.assertEqual(captured["tools"][0]["function"]["name"], "get_benchmark")

    def test_tool_calling_cycle_anthropic(self):
        blocks = [_Block("tool_use", name="get_benchmark", input={"symbol": "SAP"})]
        streams = [_AnthropicStream([], _Final(blocks, "tool_use", 15, 6)),
                   _AnthropicStream([], _Final([_Block("text", text="notiert")], "end_turn", 5, 3))]
        install_anthropic(["claude-sonnet-5"], streams)
        client = llm_client.make_client(settings_mod.Settings(llm_provider="anthropic", anthropic_model="claude-sonnet-5"))
        catalog = {"get_benchmark": {"description": "benchmark", "input_schema": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}}
        seen: list = []

        def call_tool(name, arguments, token):
            seen.append((name, arguments))
            return types.SimpleNamespace(ok=True, tool_ok=True, message="ok", kind="OK", error=None,
                                         data={"symbol": arguments["symbol"], "price": 100})

        loop = tool_loop.ToolLoop(client, catalog, call_tool, "claude-sonnet-5", provider_label="Anthropic")
        result = loop.run([], "Kurs bitte", lambda e: None, CancelToken())
        self.assertEqual(result.outcome, "done")
        self.assertEqual(seen, [("get_benchmark", {"symbol": "SAP"})])
        self.assertIn(result.rounds, (1, 2))

    # 6: a structured answer for the reasoning workflow ------------------------------------------------------------------
    def test_structured_answer_for_intelligence(self):
        captured: dict = {}
        install_openai(["gpt-4o"], openai_events('{"score": 3, "reason": "ok"}'), captured)
        client = llm_client.make_client(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        text = "".join(c.text for c in client.chat_stream("gpt-4o", [{"role": "user", "content": "json"}], response_format="json") if c.kind == "content")
        self.assertEqual(captured["response_format"], {"type": "json_object"})
        self.assertEqual(tool_loop.json.loads(text) if hasattr(tool_loop, "json") else __import__("json").loads(text), {"score": 3, "reason": "ok"})

        install_anthropic(["claude-sonnet-5"], anthropic_stream('{"score": 3}'))
        client = llm_client.make_client(settings_mod.Settings(llm_provider="anthropic", anthropic_model="claude-sonnet-5"))
        text = "".join(c.text for c in client.chat_stream("claude-sonnet-5", [{"role": "user", "content": "json"}], response_format="json") if c.kind == "content")
        self.assertEqual(__import__("json").loads(text), {"score": 3})

    # 7: a comprehensible error for an invalid configuration --------------------------------------------------------------
    def test_invalid_configuration_reports_the_cause(self):
        # the SDK exception classes are recognised by their name, exactly as the real SDKs name them
        class AuthenticationError(Exception):
            status_code = 401
            message = "invalid api key"

        install_openai([], [], {}, error=AuthenticationError("invalid api key"))
        status = llm_client.check(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        self.assertFalse(status.reachable)
        self.assertIn("API-Schlüssel ungültig", status.error)

        class NotFoundError(Exception):
            status_code = 404
            message = "model not found"

        install_openai([], [], {}, error=NotFoundError("model not found"))
        status = llm_client.check(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        self.assertIn("Modell nicht vorhanden", status.error)

        class RateLimitError(Exception):
            status_code = 429
            message = "slow down"

        install_openai([], [], {}, error=RateLimitError("slow down"))
        status = llm_client.check(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        self.assertIn("Rate-Limit", status.error)

    def test_missing_key_is_reported_before_the_request(self):
        os.environ.pop("OPENAI_API_KEY", None)
        install_openai([], [], {})
        with self.assertRaises(OllamaError) as ctx:
            llm_client.make_client(settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o"))
        self.assertIn("OPENAI_API_KEY", str(ctx.exception))

    # the connection test reports each step separately -------------------------------------------------------------------
    def test_connection_test_reports_each_step(self):
        install_openai(["gpt-4o"], openai_events("OK"), {})
        s = settings_mod.Settings(llm_provider="openai", openai_model="gpt-4o")
        steps = llm_client.test_connection(s)
        self.assertEqual([step["step"] for step in steps], ["key", "reachable", "model", "inference"])
        self.assertTrue(all(step["ok"] for step in steps))

    # credentials: the environment wins, the stored key is the fallback ---------------------------------------------------
    def test_credentials_environment_wins_over_stored(self):
        import os
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            original = settings_mod.app_dir
            settings_mod.app_dir = lambda: Path(tmp)
            try:
                os.environ.pop("OPENAI_API_KEY", None)
                self.assertEqual(credentials.credential("openai"), (None, None))
                credentials.set_key("openai", "sk-test-1234")
                self.assertEqual(credentials.credential("openai"), ("sk-test-1234", "stored"))
                self.assertTrue(credentials.status("openai")["configured"])
                self.assertEqual(credentials.status("openai")["masked"], "…1234")
                os.environ["OPENAI_API_KEY"] = "sk-env-9999"
                self.assertEqual(credentials.credential("openai")[0], "sk-env-9999")
                self.assertTrue(credentials.remove_key("openai"))
                self.assertFalse(credentials.remove_key("openai"))
            finally:
                settings_mod.app_dir = original
                os.environ.pop("OPENAI_API_KEY", None)

    # the settings page: key status at once, the model list on its own request ------------------------------------------
    def test_key_status_never_waits_for_the_provider(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from fastapi.testclient import TestClient
        from tests import test_investment_review as review
        from web.app import create_app

        def unreachable(*args, **kwargs):
            raise AssertionError("the key status must not contact the provider")

        original, original_dir = llm_client.check, settings_mod.app_dir
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            db = Path(folder) / "providers.db"
            source, dest = review.PerformanceAttributionTest()._prepare(), sqlite3.connect(db)
            source.backup(dest)
            source.close()
            dest.close()
            settings_mod.app_dir = lambda: Path(folder)
            llm_client.check = unreachable
            try:
                with TestClient(create_app(str(db)), base_url="http://127.0.0.1:8765") as client:
                    keys = client.get("/api/providers").json()["keys"]
                    self.assertEqual([k["provider"] for k in keys], list(credentials.PROVIDERS))
                    llm_client.check = lambda s, timeout=2.0: llm_client.OllamaStatus(False, error="offline")
                    listing = client.get("/api/providers/models?provider=openai").json()
                    self.assertEqual((listing["provider"], listing["reachable"], listing["models"]), ("openai", False, []))
            finally:
                llm_client.check = original
                settings_mod.app_dir = original_dir


if __name__ == "__main__":
    unittest.main()
