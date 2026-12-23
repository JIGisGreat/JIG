"""A worker's `llama-server` as JIG's own runtime reaches it (docs/ai/models/runtime.md):
OpenAI's API, with llama.cpp's own settings beside OpenAI's."""

from __future__ import annotations

from typing import Any

from . import openai
from .base import OPTIONS, Options


class Llama(openai.OpenAI):
    """A worker's `llama-server`, through OpenAI's API: its sampling settings besides OpenAI's,
    named as Options names them, and thinking and effort given to the model's chat template, as
    llama.cpp takes them."""

    closes = False
    sends = {
        **{k: v for k, v in openai.OPTIONS.items() if k != "effort"},
        **{k: k for k in OPTIONS if k not in openai.OPTIONS and k != "context"},
    }

    def _body(
        self,
        model: str,
        messages: list[dict[str, Any]],
        options: Options,
        think: bool,
        tools: list[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        body = super()._body(model, messages, options, think, tools)
        # Qwen's and others' switch; gpt-oss's effort. A template without them ignores them.
        body["chat_template_kwargs"] = {
            "enable_thinking": think,
            **({"reasoning_effort": options["effort"]} if "effort" in options else {}),
        }
        if tools:
            body["parallel_tool_calls"] = True
        return body
