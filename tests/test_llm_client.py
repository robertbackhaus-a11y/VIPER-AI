# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The provider choice of the language model: settings validation and the translation of the chat history for OpenAI/Basalt and Anthropic."""

import unittest
from dataclasses import replace

from viper_ai.shared.services import llm_client
from viper_ai.shared.services import settings as settings_mod

HISTORY = [
    {"role": "system", "content": "SYS"},
    {"role": "user", "content": "q"},
    {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "a", "arguments": {"x": 1}}}, {"function": {"name": "b", "arguments": {}}}]},
    {"role": "tool", "tool_name": "a", "content": "r1"},
    {"role": "tool", "tool_name": "b", "content": "r2"},
    {"role": "assistant", "content": "fertig"},
]


class SettingsTest(unittest.TestCase):
    def test_provider_and_model(self):
        s = replace(settings_mod.Settings(), llm_provider="basalt")
        self.assertEqual((llm_client.model(s), llm_client.base_url(s)), ("qwen4", "http://127.0.0.1:8080/v1"))
        self.assertEqual(llm_client.provider(replace(s, llm_provider="unknown")), "ollama")
        self.assertIsNone(settings_mod.validate_edit("llm_provider", "anthropic"))
        self.assertIsNotNone(settings_mod.validate_edit("llm_provider", "gemini"))
        self.assertIsNotNone(settings_mod.validate_edit("basalt_base_url", "127.0.0.1:8080"))
        self.assertIsNotNone(settings_mod.validate_edit("openai_model", " "))


class TranslationTest(unittest.TestCase):
    def test_openai_tool_results_follow_their_calls(self):
        out = llm_client.openai_messages(HISTORY)
        ids = [c["id"] for c in out[2]["tool_calls"]]
        self.assertEqual([m["tool_call_id"] for m in out[3:5]], ids)
        self.assertEqual(out[2]["tool_calls"][0]["function"]["arguments"], '{"x": 1}')

    def test_anthropic_system_and_grouped_tool_results(self):
        system, messages, _ = llm_client.anthropic_request(HISTORY)
        self.assertEqual(system, "SYS")
        self.assertEqual([m["role"] for m in messages], ["user", "assistant", "user", "assistant"])
        uses = [b["id"] for b in messages[1]["content"] if b["type"] == "tool_use"]
        self.assertEqual([b["tool_use_id"] for b in messages[2]["content"]], uses)

    def test_anthropic_replays_its_own_blocks(self):
        raw = [{"type": "thinking", "thinking": "", "signature": "S"}, {"type": "tool_use", "id": "toolu_A", "name": "a", "input": {}}]
        history = [{"role": "user", "content": "q"}, {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "a", "arguments": {}}}],
                                                       "provider_content": raw}, {"role": "tool", "tool_name": "a", "content": "r"}]
        _, messages, _ = llm_client.anthropic_request(history)
        self.assertEqual(messages[1]["content"], raw)
        self.assertEqual(messages[2]["content"][0]["tool_use_id"], "toolu_A")


if __name__ == "__main__":
    unittest.main()
