"""A small LLM layer: one interface, a Gemini implementation, and a scripted fake for tests.

The agent and extractor only talk to `LLM`. That keeps the Gemini SDK in one
file, makes the tool loop testable offline, and makes another provider
(a local model, another free API) a drop-in swap.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


class LLMError(RuntimeError):
    """Raised with a message that is safe to show in the UI."""


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    id: str | None = None


@dataclass
class ModelTurn:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None  # provider message, appended back to history as-is


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema


class LLM(Protocol):
    name: str

    def chat(self, system: str, history: list[Any], tools: list[ToolSpec], allow_tools: bool = True) -> ModelTurn: ...
    def user_message(self, text: str) -> Any: ...
    def tool_results(self, results: list[tuple[ToolCall, Any]]) -> Any: ...
    def json(self, system: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]: ...
    def transcribe(self, png: bytes) -> str: ...


class GeminiLLM:
    """Google Gemini through the `google-genai` SDK. Works with a free AI Studio key."""

    def __init__(self, api_key: str | None = None, model: str | None = None, temperature: float = 0.1, guard: Any = None):
        from google import genai  # imported lazily so offline mode needs no key

        key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise LLMError("No Gemini API key. Set GEMINI_API_KEY or paste a key in the app.")
        self.client = genai.Client(api_key=key)
        self.model = model or DEFAULT_MODEL
        self.name = f"gemini:{self.model}"
        self.temperature = temperature
        self.guard = guard  # shared limits for the server's demo key; None for a visitor's own key

    # -- calls with retry on rate limits (free tier returns 429 quickly) -------
    def _generate(self, contents: Any, config: Any) -> Any:
        from google.genai import errors

        delay = 4.0
        for attempt in range(3):
            if self.guard is not None:  # every call on the demo key passes the shared limits
                ok, msg = self.guard.call_wait(max_wait=20)
                if not ok:
                    raise LLMError(msg)
            try:
                return self.client.models.generate_content(model=self.model, contents=contents, config=config)
            except errors.APIError as e:
                code = getattr(e, "code", None)
                if code == 429 and attempt < 2:
                    time.sleep(delay)
                    delay *= 2
                    continue
                if code == 429:
                    raise LLMError("Gemini free-tier rate limit reached. Wait a minute (or until the daily reset) and retry.") from e
                if code in (400, 401, 403):
                    detail = str(getattr(e, "message", "") or "")[:200]
                    raise LLMError(f"Gemini rejected the request ({code}): {detail} Check the API key and model name '{self.model}'.") from e
                raise LLMError(f"Gemini error {code}: {getattr(e, 'message', e)}") from e
        raise LLMError("Gemini request failed")

    def chat(self, system: str, history: list[Any], tools: list[ToolSpec], allow_tools: bool = True) -> ModelTurn:
        from google.genai import types

        decls = [types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters) for t in tools]
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self.temperature,
            tools=[types.Tool(function_declarations=decls)] if decls else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            # On the last step the tools stay declared (history has tool calls) but calling is switched off.
            tool_config=None if allow_tools else types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode=types.FunctionCallingConfigMode.NONE)),
        )
        resp = self._generate(history, config)
        if not resp.candidates or resp.candidates[0].content is None:
            raise LLMError("Gemini returned no answer (possibly blocked by safety filters).")
        content = resp.candidates[0].content
        turn = ModelTurn(raw=content)
        for part in content.parts or []:
            if part.function_call:
                fc = part.function_call
                turn.calls.append(ToolCall(fc.name, dict(fc.args or {}), getattr(fc, "id", None)))
            elif part.text and not part.thought:
                turn.text += part.text
        return turn

    def user_message(self, text: str) -> Any:
        from google.genai import types

        return types.Content(role="user", parts=[types.Part.from_text(text=text)])

    def tool_results(self, results: list[tuple[ToolCall, Any]]) -> Any:
        from google.genai import types

        parts = [types.Part.from_function_response(name=c.name, response={"result": r}) for c, r in results]
        return types.Content(role="user", parts=parts)

    def json(self, system: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.0,
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        resp = self._generate(prompt, config)
        try:
            return json.loads(resp.text or "{}")
        except json.JSONDecodeError as e:
            raise LLMError("Gemini returned malformed JSON for extraction.") from e

    def transcribe(self, png: bytes) -> str:
        from google.genai import types

        prompt = (
            "Transcribe all text on this document page exactly as written, in reading order. "
            "Keep Arabic in Arabic and English in English. Do not translate or summarise. Output plain text only."
        )
        resp = self._generate([types.Part.from_bytes(data=png, mime_type="image/png"), prompt], types.GenerateContentConfig(temperature=0.0))
        return resp.text or ""


class ScriptedLLM:
    """Deterministic fake for tests: replays a list of ModelTurns and canned JSON."""

    name = "scripted"

    def __init__(self, turns: list[ModelTurn] | None = None, json_reply: dict[str, Any] | None = None):
        self.turns = list(turns or [])
        self.json_reply = json_reply or {}
        self.seen: list[Any] = []

    def chat(self, system: str, history: list[Any], tools: list[ToolSpec], allow_tools: bool = True) -> ModelTurn:
        self.allow_tools = allow_tools
        self.seen = list(history)
        return self.turns.pop(0) if self.turns else ModelTurn(text="(no more scripted turns)")

    def user_message(self, text: str) -> Any:
        return {"role": "user", "text": text}

    def tool_results(self, results: list[tuple[ToolCall, Any]]) -> Any:
        return {"role": "tool", "results": [(c.name, r) for c, r in results]}

    def json(self, system: str, prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        return self.json_reply

    def transcribe(self, png: bytes) -> str:
        return ""
