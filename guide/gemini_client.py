"""Gemini adapter: lets the same agents run on Google Gemini (free tier) instead of Claude.

The agents talk to a client in the shape of the Anthropic SDK:
`client.beta.messages.create(...)` / `client.messages.create(...)` returning `.content` blocks
(`text` / `tool_use`), `.stop_reason` and `.usage`. This class takes the same arguments,
translates them to the Gemini REST API (generateContent) and translates the answer back.
So the planner, the critic, the baselines and the judge need no changes: set
GUIDE_MODEL=gemini-... and GEMINI_API_KEY in .env.

Not supported (ignored): prompt caching, effort, server-side fallbacks. Uses httpx, which
is already a dependency.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import time
from types import SimpleNamespace
from typing import Any

import httpx

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_STATUS = {429, 500, 503}
MAX_RETRIES = 6
MAX_WAIT_S = 90
REFUSAL_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


class GeminiError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(f"{status_code} {message}")
        self.status_code, self.message = status_code, message


class ModelContent(list):
    """The `.content` of a response. Remembers Gemini's raw parts (with thought signatures,
    which Gemini 3 requires to be sent back unchanged in the next request)."""

    raw_parts: list[dict]


def is_gemini(model: str | None) -> bool:
    return bool(model) and model.startswith("gemini")


def tool_config(tool_choice: dict) -> dict:
    """Claude-style tool_choice → Gemini toolConfig. {"type": "tool", "name": X} forces a call of X."""
    kind = tool_choice.get("type")
    if kind == "tool":
        return {"functionCallingConfig": {"mode": "ANY", "allowedFunctionNames": [tool_choice["name"]]}}
    if kind == "any":
        return {"functionCallingConfig": {"mode": "ANY"}}
    return {"functionCallingConfig": {"mode": "AUTO"}}


class GeminiClient:
    def __init__(self, api_key: str | None = None, http: Any | None = None, sleep=time.sleep):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if not self.api_key:
            raise GeminiError(401, "No GEMINI_API_KEY. Add it to .env.")
        self.http = http or httpx.Client(timeout=180)
        self.sleep = sleep
        self._ids = itertools.count(1)
        self.messages = SimpleNamespace(create=self.create)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    # --- request ------------------------------------------------------------------------
    def create(self, *, model: str, messages: list, system: Any = None, tools: list | None = None,
               max_tokens: int = 8000, output_config: dict | None = None, tool_choice: dict | None = None,
               **_ignored: Any) -> Any:
        body: dict[str, Any] = {"contents": to_contents(messages),
                                "generationConfig": {"maxOutputTokens": max_tokens}}
        sys_text = system_text(system)
        if sys_text:
            body["systemInstruction"] = {"parts": [{"text": sys_text}]}
        if tools:
            body["tools"] = [{"functionDeclarations": [
                {"name": t["name"], "description": t.get("description", ""),
                 "parametersJsonSchema": t["input_schema"]} for t in tools]}]
        if tools and tool_choice:
            body["toolConfig"] = tool_config(tool_choice)
        fmt = (output_config or {}).get("format")
        if fmt and fmt.get("type") == "json_schema":
            body["generationConfig"].update(responseMimeType="application/json",
                                            responseJsonSchema=fmt["schema"])
        return self.to_response(self._post(model, body))

    def _post(self, model: str, body: dict) -> dict:
        for attempt in range(MAX_RETRIES + 1):
            try:
                r = self.http.post(API.format(model=model), headers={"x-goog-api-key": self.api_key}, json=body)
            except httpx.TransportError as exc:  # timeouts, dropped connections
                if attempt == MAX_RETRIES:
                    raise GeminiError(504, f"network error: {exc!r}") from exc
                self.sleep(5 * 2 ** attempt)
                continue
            if r.status_code == 200:
                return r.json()
            try:
                err = r.json().get("error", {})
            except ValueError:
                err = {"message": r.text[:300]}
            daily = "per day" in err.get("message", "")  # waiting won't help until tomorrow
            if r.status_code not in RETRY_STATUS or daily or attempt == MAX_RETRIES:
                raise GeminiError(r.status_code, err.get("message", "")[:500])
            self.sleep(min(MAX_WAIT_S, retry_delay(err) or 5 * 2 ** attempt))
        raise AssertionError("unreachable")

    # --- response -----------------------------------------------------------------------
    def to_response(self, j: dict) -> Any:
        cands = j.get("candidates") or []
        if not cands:  # the prompt itself was blocked
            return SimpleNamespace(content=ModelContent(), stop_reason="refusal", usage=to_usage(j))
        cand = cands[0]
        parts = (cand.get("content") or {}).get("parts") or []
        blocks = ModelContent()
        blocks.raw_parts = parts
        for p in parts:
            if "functionCall" in p:
                fc = p["functionCall"]
                call_id = fc.get("id") or f"call_{next(self._ids)}"
                p["functionCall"]["id"] = call_id  # sent back with the result
                blocks.append(SimpleNamespace(type="tool_use", id=call_id, name=fc["name"],
                                              input=fc.get("args") or {}))
            elif "text" in p and not p.get("thought"):
                blocks.append(SimpleNamespace(type="text", text=p["text"]))
        reason = cand.get("finishReason", "STOP")
        if reason == "MAX_TOKENS":
            stop = "max_tokens"
        elif reason in REFUSAL_REASONS:
            stop = "refusal"
        else:
            stop = "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn"
        return SimpleNamespace(content=blocks, stop_reason=stop, usage=to_usage(j))


def system_text(system: Any) -> str:
    if not system:
        return ""
    if isinstance(system, str):
        return system
    return "\n\n".join(b.get("text", "") for b in system if isinstance(b, dict))


def to_contents(messages: list) -> list[dict]:
    """Anthropic-style messages → Gemini contents."""
    out: list[dict] = []
    names: dict[str, str] = {}  # tool_use id → tool name (Gemini's functionResponse needs the name)
    for m in messages:
        content = m["content"]
        if m["role"] == "assistant":
            raw = getattr(content, "raw_parts", None)
            if raw is not None:
                parts = raw
            else:  # built by hand (e.g. in tests)
                parts = []
                for b in content:
                    if b.type == "text":
                        parts.append({"text": b.text})
                    elif b.type == "tool_use":
                        parts.append({"functionCall": {"id": b.id, "name": b.name, "args": b.input}})
            for b in content:
                if getattr(b, "type", None) == "tool_use":
                    names[b.id] = b.name
            out.append({"role": "model", "parts": parts or [{"text": ""}]})
            continue
        if isinstance(content, str):
            out.append({"role": "user", "parts": [{"text": content}]})
            continue
        parts = []
        for b in content:
            if b.get("type") == "tool_result":
                key = "error" if b.get("is_error") else "result"
                parts.append({"functionResponse": {
                    "id": b["tool_use_id"], "name": names.get(b["tool_use_id"], "tool"),
                    "response": {key: _maybe_json(b.get("content", ""))}}})
            elif b.get("type") == "text":
                parts.append({"text": b["text"]})
        out.append({"role": "user", "parts": parts})
    return out


def _maybe_json(s: Any) -> Any:
    if not isinstance(s, str):
        return s
    try:
        return json.loads(s)
    except ValueError:
        return s


def to_usage(j: dict) -> Any:
    u = j.get("usageMetadata") or {}
    cached = u.get("cachedContentTokenCount", 0)
    return SimpleNamespace(
        input_tokens=u.get("promptTokenCount", 0) - cached,
        cache_creation_input_tokens=0,
        cache_read_input_tokens=cached,
        output_tokens=u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0),
    )


def retry_delay(err: dict) -> float | None:
    """Gemini says how long to wait in a RetryInfo detail, e.g. '37s'."""
    for d in err.get("details", []) or []:
        m = re.fullmatch(r"([\d.]+)s", str(d.get("retryDelay", "")))
        if m:
            return float(m.group(1)) + 1
    return None
