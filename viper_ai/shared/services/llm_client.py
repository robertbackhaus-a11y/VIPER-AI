# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The language model of the chat and the reasoning workflow, chosen in the settings (``llm_provider``).

* ``ollama``: the local Ollama (``ollama_client``, standard library only).
* ``basalt``: a local Basalt server (https://github.com/jesdga95/basalt), through its OpenAI-compatible API (``/v1/chat/completions``).
* ``openai``: the OpenAI API.
* ``anthropic``: the Claude API.

Every client offers the same ``chat_stream`` as :class:`ollama_client.OllamaClient`: the messages in Ollama's form (``tool_calls`` without ids,
``role=tool`` with ``tool_name``), the tools in OpenAI's function form, chunks of the same kinds, failures as :class:`ollama_client.OllamaError`.
So the tool loop and the reasoning workflow do not know which provider answers.

API keys are never stored in ``settings.json``: :mod:`credentials` keeps them in ``credentials.json`` of the settings folder, and a key in
the environment (``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``, optional ``BASALT_API_KEY``) wins over the stored one.  The provider SDKs
(``openai``, ``anthropic``) are imported only when that provider is used.
"""

from __future__ import annotations

import json
import os
from typing import Any, Iterator, Optional

from . import credentials
from .ollama_client import (CANCELLED, HTTP_ERROR, MODEL_MISSING, PROTOCOL, TIMEOUT, UNREACHABLE, CancelToken, Chunk, OllamaClient, OllamaError,
                            OllamaStatus, _normalize_call, check_ollama)
from ..i18n import T

PROVIDERS = ("ollama", "basalt", "openai", "anthropic")
LABELS = {"ollama": "Ollama", "basalt": "Basalt", "openai": "OpenAI", "anthropic": "Anthropic"}
KEY_ENV = {"basalt": "BASALT_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
ANTHROPIC_MAX_TOKENS = 64_000
# Claude 5 models: adaptive thinking with tolerant thinking-block binding (the chat shortens old tool results) and server-side fallback on refusal
_CLAUDE_5 = ("claude-opus-5", "claude-sonnet-5", "claude-fable-5", "claude-mythos-5", "claude-haiku-5")
_CLAUDE_FALLBACK = ("claude-opus-5", "claude-sonnet-5", "claude-fable-5")


def provider(settings) -> str:
    return settings.llm_provider if settings.llm_provider in PROVIDERS else "ollama"


def model(settings) -> str:
    return getattr(settings, f"{provider(settings)}_model")


def base_url(settings) -> str:
    p = provider(settings)
    return {"ollama": settings.ollama_base_url, "basalt": settings.basalt_base_url, "openai": settings.openai_base_url}.get(p, "https://api.anthropic.com")


def label(settings) -> str:
    return LABELS[provider(settings)]


def make_client(settings, timeout: float = 300.0):
    """The client of the configured provider (``chat_stream`` as in ``OllamaClient``)."""
    p = provider(settings)
    if p == "ollama":
        return OllamaClient(settings.ollama_base_url, timeout=timeout)
    if p == "anthropic":
        return AnthropicClient(timeout)
    return OpenAICompatClient(p, base_url(settings), timeout)


def check(settings, timeout: float = 2.0) -> OllamaStatus:
    """Reachability and model list of the configured provider (never raises, never loads a model)."""
    p = provider(settings)
    if p == "ollama":
        return check_ollama(settings.ollama_base_url, timeout)
    try:
        return make_client(settings, timeout).status()
    except OllamaError as exc:
        return OllamaStatus(False, error=str(exc))
    except Exception as exc:  # noqa: BLE001 - a diagnostic must not fail
        return OllamaStatus(False, error=f"{type(exc).__name__}: {exc}"[:200])


def api_key(p: str) -> Optional[str]:
    """The key of ``p``: the environment first, then ``credentials.json`` (never raises)."""
    key, _ = credentials.credential(p)
    return key


def models(settings, timeout: float = 15.0) -> dict[str, Any]:
    """``{"reachable", "models", "error"}`` of the configured provider: the model list of the settings page, never raises."""
    status = check(settings, timeout)
    return {"reachable": status.reachable, "models": list(status.models or []), "error": status.error or None}


def test_connection(settings, model_name: Optional[str] = None, timeout: float = 30.0) -> list[dict[str, Any]]:
    """``Verbindung testen`` in four separate steps, so the message names the one that failed instead of a general provider error.

    Key, reachability and model list are checked first; the short inference only runs when a model is known, and its failure text is the
    provider's own.  Never raises.
    """
    p = provider(settings)
    steps: list[dict[str, Any]] = []
    key, source = credentials.credential(p)
    if p in KEY_ENV:
        steps.append({"step": "key", "ok": key is not None,
                      "message": T("Schlüssel vorhanden ({0})", {"environment": T("aus der Umgebungsvariable {0}", KEY_ENV[p]),
                                                                 "stored": T("hinterlegt")}.get(source or "", T("nicht gesetzt")))})
    else:
        steps.append({"step": "key", "ok": True, "message": T("Der Anbieter braucht keinen API-Schlüssel.")})
    status = check(settings, timeout)
    steps.append({"step": "reachable", "ok": status.reachable, "message": status.error or T("{0} erreichbar", label(settings)),
                  "version": status.version})
    chosen = str(model_name or model(settings) or "")
    known = bool(status.models) and (not status.models or chosen in list(status.models))
    steps.append({"step": "model", "ok": known, "model": chosen,
                  "message": T("Modell {0} verfügbar", chosen) if known else T("Modell {0} nicht in der Modellliste des Anbieters", chosen)})
    if not known:
        steps.append({"step": "inference", "ok": False, "message": T("Keine Inferenz: zuerst ein verfügbares Modell wählen.")})
        return steps
    try:
        client = make_client(settings, timeout)
        text = "".join(c.text for c in client.chat_stream(chosen, [{"role": "user", "content": "OK"}], token=CancelToken()) if c.kind == "content")
        steps.append({"step": "inference", "ok": True, "message": T("Antwort des Modells empfangen ({0} Zeichen)", len(text))})
    except OllamaError as exc:
        steps.append({"step": "inference", "ok": False, "message": str(exc)})
    except Exception as exc:  # noqa: BLE001 - a test must report, not fail
        steps.append({"step": "inference", "ok": False, "message": f"{type(exc).__name__}: {exc}"[:300]})
    return steps


def _api_key(p: str) -> Optional[str]:
    key = api_key(p)
    if not key and p != "basalt":  # Basalt runs without a key unless its server was started with --api-key
        raise OllamaError(HTTP_ERROR, T("API-Schlüssel fehlt: {0} setzen oder den Schlüssel in den Einstellungen hinterlegen", KEY_ENV[p]))
    return key or None


def _sdk_error(exc: Exception, token: CancelToken, who: str) -> OllamaError:
    """An ``openai``/``anthropic`` SDK exception as ``OllamaError`` (both SDKs have the same class names)."""
    if token.cancelled:
        return OllamaError(CANCELLED, T("abgebrochen"))
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    message = str(getattr(exc, "message", "") or exc)[:300]
    if name == "APITimeoutError":
        return OllamaError(TIMEOUT, T("Zeitüberschreitung beim Warten auf {0}", who))
    if name == "APIConnectionError":
        return OllamaError(UNREACHABLE, T("{0} nicht erreichbar", who))
    if name == "AuthenticationError":
        return OllamaError(HTTP_ERROR, T("{0}: API-Schlüssel ungültig ({1})", who, message), status)
    if name == "PermissionDeniedError":
        return OllamaError(HTTP_ERROR, T("{0}: Zugriff verweigert – der Schlüssel darf dieses Modell nicht verwenden ({1})", who, message), status)
    if name == "RateLimitError":
        return OllamaError(HTTP_ERROR, T("{0}: Kontingent oder Rate-Limit erreicht ({1})", who, message), status)
    if name in ("BadRequestError", "UnprocessableEntityError"):
        return OllamaError(HTTP_ERROR, T("{0}: Anfrage abgelehnt – Modell oder Request-Parameter prüfen ({1})", who, message), status)
    if name == "NotFoundError":
        return OllamaError(MODEL_MISSING, T("{0}: Modell nicht vorhanden ({1})", who, message), status)
    if status is not None:
        return OllamaError(HTTP_ERROR, f"{who}: HTTP {status}: {message}", status)
    return OllamaError(PROTOCOL, f"{who}: {name}: {message}")


def _arguments(call: dict[str, Any]) -> dict[str, Any]:
    function = call.get("function") if isinstance(call.get("function"), dict) else call
    return {"name": str(function.get("name") or ""), "arguments": function.get("arguments") if isinstance(function.get("arguments"), dict) else {}}


# -- OpenAI and Basalt (Chat Completions) ---------------------------------------------------------------------
def openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ollama messages -> Chat Completions messages: tool calls get ids by position, each tool result the id of its call (in order)."""
    out: list[dict[str, Any]] = []
    pending: list[str] = []
    for i, m in enumerate(messages):
        role = m.get("role")
        if role == "assistant" and m.get("tool_calls"):
            calls = []
            for j, c in enumerate(m["tool_calls"]):
                a = _arguments(c)
                calls.append({"id": f"call_{i}_{j}", "type": "function", "function": {"name": a["name"], "arguments": json.dumps(a["arguments"], ensure_ascii=False)}})
            pending = [c["id"] for c in calls]
            out.append({"role": "assistant", "content": m.get("content") or None, "tool_calls": calls})
        elif role == "tool":
            out.append({"role": "tool", "tool_call_id": pending.pop(0) if pending else f"call_{i}", "content": str(m.get("content") or "")})
        else:
            out.append({"role": role, "content": str(m.get("content") or "")})
    return out


class OpenAICompatClient:
    """OpenAI or Basalt through the ``openai`` SDK (Chat Completions, streamed)."""

    def __init__(self, which: str, url: str, timeout: float) -> None:
        import openai

        self.which, self.who = which, LABELS[which]
        self.client = openai.OpenAI(api_key=_api_key(which) or "basalt", base_url=url, timeout=timeout, max_retries=1)

    def status(self) -> OllamaStatus:
        token = CancelToken()
        try:
            models = sorted(m.id for m in self.client.models.list())
        except Exception as exc:  # noqa: BLE001
            return OllamaStatus(False, error=str(_sdk_error(exc, token, self.who)))
        return OllamaStatus(True, "", models)

    def chat_stream(self, model: str, messages: list[dict[str, Any]], tools: Optional[list[dict[str, Any]]] = None, think: Optional[bool] = None,
                    token: Optional[CancelToken] = None, response_format: Optional[str] = None) -> Iterator[Chunk]:
        """``think`` is not sent: Basalt's reasoning effort is set per model in its ``basalt_config.json``, OpenAI's by the model."""
        token = token or CancelToken()
        body: dict[str, Any] = {"model": model, "messages": openai_messages(messages), "stream": True, "stream_options": {"include_usage": True}}
        if tools:
            body["tools"] = tools
        if response_format == "json":
            body["response_format"] = {"type": "json_object"}
        token.attach(self.client)  # closing the client aborts the request while it waits for the first byte
        try:
            stream = self.client.chat.completions.create(**body)
            token.attach(stream)
            calls: dict[int, dict[str, str]] = {}
            stats: dict[str, Any] = {}
            for event in stream:
                if token.cancelled:
                    raise OllamaError(CANCELLED, T("abgebrochen"))
                if event.usage:
                    stats = {"prompt_eval_count": event.usage.prompt_tokens, "eval_count": event.usage.completion_tokens}
                for choice in event.choices:
                    delta = choice.delta
                    thinking = getattr(delta, "reasoning_content", None)
                    if thinking:
                        yield Chunk("thinking", str(thinking))
                    if delta.content:
                        yield Chunk("content", delta.content)
                    for tc in delta.tool_calls or []:
                        slot = calls.setdefault(tc.index, {"name": "", "arguments": ""})
                        if tc.function and tc.function.name:
                            slot["name"] += tc.function.name
                        if tc.function and tc.function.arguments:
                            slot["arguments"] += tc.function.arguments
                    if choice.finish_reason:
                        stats["done_reason"] = choice.finish_reason
            if calls:
                yield Chunk("tool_calls", tool_calls=[_normalize_call({"function": calls[i]}) for i in sorted(calls)])
            yield Chunk("done", stats=stats)
        except OllamaError:
            raise
        except Exception as exc:  # noqa: BLE001 - SDK errors become OllamaError
            raise _sdk_error(exc, token, self.who) from exc
        finally:
            token.detach()


# -- Anthropic (Messages API) ---------------------------------------------------------------------------------
def anthropic_request(messages: list[dict[str, Any]], tools: Optional[list[dict[str, Any]]] = None) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Ollama messages -> ``(system, messages, tools)`` of the Messages API.

    An assistant message that came from Claude carries its own content blocks (``provider_content``, thinking blocks included) and is sent back
    unchanged; consecutive tool results form one user message of ``tool_result`` blocks.
    """
    system = "\n\n".join(str(m.get("content") or "") for m in messages if m.get("role") == "system")
    out: list[dict[str, Any]] = []
    pending: list[str] = []
    for i, m in enumerate(messages):
        role = m.get("role")
        if role == "system":
            continue
        if role == "assistant":
            blocks = m.get("provider_content")
            if not isinstance(blocks, list):
                blocks = [{"type": "text", "text": str(m["content"])}] if m.get("content") else []
                for j, c in enumerate(m.get("tool_calls") or []):
                    a = _arguments(c)
                    blocks.append({"type": "tool_use", "id": f"toolu_{i}_{j}", "name": a["name"], "input": a["arguments"]})
            pending = [b["id"] for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"]
            out.append({"role": "assistant", "content": blocks or [{"type": "text", "text": ""}]})
        elif role == "tool":
            block = {"type": "tool_result", "tool_use_id": pending.pop(0) if pending else f"toolu_{i}", "content": str(m.get("content") or "")}
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list) and out[-1]["content"][-1].get("type") == "tool_result":
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        else:
            out.append({"role": "user", "content": str(m.get("content") or "")})
    claude_tools = [{"name": t["function"]["name"], "description": t["function"].get("description") or t["function"]["name"],
                     "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}}} for t in tools or []]
    return system, out, claude_tools


class AnthropicClient:
    """Claude through the ``anthropic`` SDK (Messages API, streamed)."""

    who = "Anthropic"

    def __init__(self, timeout: float) -> None:
        import anthropic

        self.client = anthropic.Anthropic(api_key=_api_key("anthropic"), timeout=timeout, max_retries=1)

    def status(self) -> OllamaStatus:
        token = CancelToken()
        try:
            models = sorted(m.id for m in self.client.models.list(limit=100))
        except Exception as exc:  # noqa: BLE001
            return OllamaStatus(False, error=str(_sdk_error(exc, token, self.who)))
        return OllamaStatus(True, "", models)

    def chat_stream(self, model: str, messages: list[dict[str, Any]], tools: Optional[list[dict[str, Any]]] = None, think: Optional[bool] = None,
                    token: Optional[CancelToken] = None, response_format: Optional[str] = None) -> Iterator[Chunk]:
        """``response_format`` needs nothing here: the prompts of the reasoning workflow ask for JSON and ``parse_json`` extracts it.
        ``think`` raises the effort to ``high``; Claude 5 models always think adaptively."""
        token = token or CancelToken()
        system, claude_messages, claude_tools = anthropic_request(messages, tools)
        body: dict[str, Any] = {"model": model, "max_tokens": ANTHROPIC_MAX_TOKENS, "messages": claude_messages, "betas": []}
        if system:
            body["system"] = system
        if claude_tools:
            body["tools"] = claude_tools
        if think:
            body["output_config"] = {"effort": "high"}
        if model.startswith(_CLAUDE_5):
            body["betas"].append("thinking-binding-controls-2026-08-01")
            body["thinking"] = {"type": "adaptive", "block_binding": {"prefix_mismatch_behavior": "drop_block"}}
        if model.startswith(_CLAUDE_FALLBACK):
            body["betas"].append("server-side-fallback-2026-07-01")
            body["fallbacks"] = "default"
        token.attach(self.client)
        try:
            with self.client.beta.messages.stream(**body) as stream:
                token.attach(stream)
                for event in stream:
                    if token.cancelled:
                        raise OllamaError(CANCELLED, T("abgebrochen"))
                    if event.type == "content_block_delta":
                        if event.delta.type == "text_delta":
                            yield Chunk("content", event.delta.text)
                        elif event.delta.type == "thinking_delta":
                            yield Chunk("thinking", event.delta.thinking)
                final = stream.get_final_message()
            if final.stop_reason == "refusal":
                raise OllamaError(HTTP_ERROR, T("Anthropic: Anfrage vom Modell abgelehnt (refusal)"))
            calls = [{"name": b.name, "arguments": dict(b.input or {})} for b in final.content if b.type == "tool_use"]
            if calls:
                yield Chunk("tool_calls", tool_calls=calls)
            raw = [b.model_dump(mode="json", exclude_none=True) for b in final.content]
            yield Chunk("done", stats={"done_reason": final.stop_reason, "prompt_eval_count": final.usage.input_tokens,
                                       "eval_count": final.usage.output_tokens}, raw=raw)
        except OllamaError:
            raise
        except Exception as exc:  # noqa: BLE001 - SDK errors become OllamaError
            raise _sdk_error(exc, token, self.who) from exc
        finally:
            token.detach()
