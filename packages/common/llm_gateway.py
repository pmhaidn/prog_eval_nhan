"""Provider-agnostic LLM gateway (OpenAI-compatible Chat Completions API).

Works with OpenAI, Azure/OpenRouter/Groq/Together, Google Gemini's OpenAI
endpoint, vLLM/Ollama/LM Studio (local) - anything exposing
``POST {LLM_BASE_URL}/chat/completions``.

Environment
-----------
LLM_API_KEY      API key. If empty (and LLM_BASE_URL is not local), the gateway
                 returns the caller's ``fallback`` text and marks ``fallback=True``.
LLM_BASE_URL     default https://api.openai.com/v1
LLM_MODEL        default gpt-4o-mini
LLM_TIMEOUT_S    default 30
LLM_TEMPERATURE  default 0.3
LLM_MAX_TOKENS   default 700

Every call returns an :class:`LLMResult`; callers should persist it (prompt,
response, model, latency, fallback/blocked flags) for research logging.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    latency_ms: int
    fallback: bool
    blocked: bool = False
    block_reason: Optional[str] = None
    error: Optional[str] = None
    messages: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _cfg() -> Dict[str, Any]:
    return {
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
        "base_url": os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        "model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
        "timeout": float(os.getenv("LLM_TIMEOUT_S", "30")),
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0.3")),
        "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "700")),
    }


def is_configured() -> bool:
    c = _cfg()
    local = any(h in c["base_url"] for h in ("localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal"))
    return bool(c["api_key"]) or local


def chat(messages: List[Dict[str, str]], *, fallback: str,
         output_filter: Optional[Callable[[str], Optional[str]]] = None,
         temperature: Optional[float] = None, max_tokens: Optional[int] = None) -> LLMResult:
    """Send ``messages`` and return the answer.

    ``output_filter(text)`` may return a reason string to block the answer
    (e.g. it contains a complete code solution); the fallback is then returned
    with ``blocked=True``.
    """
    c = _cfg()
    t0 = time.perf_counter()
    if not is_configured():
        return LLMResult(text=fallback, provider="template", model="none", latency_ms=0,
                         fallback=True, messages=messages)
    body = {"model": c["model"], "messages": messages,
            "temperature": c["temperature"] if temperature is None else temperature,
            "max_tokens": c["max_tokens"] if max_tokens is None else max_tokens}
    req = urllib.request.Request(f"{c['base_url']}/chat/completions", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {c['api_key']}"} if c["api_key"] else {})},
                                 method="POST")
    provider = c["base_url"].split("//")[-1].split("/")[0]
    try:
        with urllib.request.urlopen(req, timeout=c["timeout"]) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
        model = data.get("model", c["model"])
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, KeyError) as e:
        detail = getattr(e, "code", None) or type(e).__name__
        return LLMResult(text=fallback, provider=provider, model=c["model"],
                         latency_ms=int((time.perf_counter() - t0) * 1000), fallback=True,
                         error=f"LLM call failed: {detail}", messages=messages)
    latency = int((time.perf_counter() - t0) * 1000)
    if not text.strip():
        return LLMResult(text=fallback, provider=provider, model=model, latency_ms=latency,
                         fallback=True, error="empty response", messages=messages)
    if output_filter:
        reason = output_filter(text)
        if reason:
            return LLMResult(text=fallback, provider=provider, model=model, latency_ms=latency,
                             fallback=True, blocked=True, block_reason=reason, messages=messages)
    return LLMResult(text=text.strip(), provider=provider, model=model, latency_ms=latency,
                     fallback=False, messages=messages)


# ------------------------------------------------------------ prompt loading
class PromptLibrary:
    """Loads ``agent_prompts.json`` copied from the tenant folder.

    Accepts either ``{"agents": {...}}``, ``{"prompts": {...}}`` or a flat mapping
    ``{key: str | {"system_prompt": str, ...}}``.
    """

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.data: Dict[str, Any] = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def _flat(self) -> Dict[str, Any]:
        for k in ("agents", "prompts", "agent_prompts"):
            if isinstance(self.data.get(k), dict):
                return self.data[k]
            if isinstance(self.data.get(k), list):
                return {str(i.get("id") or i.get("agent_id") or i.get("name") or n): i
                        for n, i in enumerate(self.data[k]) if isinstance(i, dict)}
        return self.data

    def keys(self) -> List[str]:
        return list(self._flat().keys())

    def system_prompt(self, key: str, default: str = "") -> str:
        item = self._flat().get(key)
        if isinstance(item, str):
            return item
        if isinstance(item, dict):
            for k in ("system_prompt", "system", "prompt", "template", "instructions"):
                v = item.get(k)
                if isinstance(v, str) and v.strip():
                    return v
                if isinstance(v, list):
                    return "\n".join(map(str, v))
        return default

    def find(self, *keywords: str, default: str = "") -> str:
        """First prompt whose key contains any keyword (case-insensitive)."""
        for key in self.keys():
            if any(kw.lower() in key.lower() for kw in keywords):
                p = self.system_prompt(key)
                if p:
                    return p
        return default
