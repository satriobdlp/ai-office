"""Lapisan model: 9Router ATAU langsung ke Claude (Anthropic), Gemini (Google), GPT (OpenAI).

Penulisan model di config/env:
  karyawan-ai                         -> penyedia bawaan (9Router bila dikonfigurasi)
  anthropic:claude-sonnet-...         -> langsung ke API Anthropic (Messages API, adaptor native)
  gemini:gemini-2.5-pro               -> langsung ke Gemini (endpoint kompatibel OpenAI)
  openai:gpt-...                      -> langsung ke OpenAI
  anthropic:A, gemini:B, 9router:C    -> RANTAI CADANGAN: dicoba berurutan bila yang depan gagal

Format internal pesan & tool = format OpenAI (role/tool_calls). Adaptor Anthropic menerjemahkan bolak-balik.
Setiap balasan membawa `usage` {in, out} untuk pencatatan token.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

import httpx


class LLMError(Exception):
    pass


RETRY_STATUS = {429, 500, 502, 503, 504, 529}


def _post(url: str, payload: dict, headers: dict, timeout: float, retries: int, label: str) -> dict:
    last = "unknown"
    for attempt in range(retries + 1):
        try:
            r = httpx.post(url, json=payload, headers=headers, timeout=timeout)
            if r.status_code in RETRY_STATUS:
                last = f"HTTP {r.status_code}: {r.text[:200]}"
            elif r.status_code >= 400:
                raise LLMError(f"{label} HTTP {r.status_code}: {r.text[:300]}")
            else:
                return r.json()
        except (httpx.TimeoutException, httpx.TransportError) as e:
            last = f"{type(e).__name__}: {e}"
        if attempt < retries:
            time.sleep((1, 3, 8)[min(attempt, 2)])
    raise LLMError(f"Gagal menghubungi {label} setelah {retries + 1} percobaan ({last}).")


# ---------------------------------------------------------------- OpenAI-compatible (9Router, OpenAI, Gemini)
class OpenAICompat:
    def __init__(self, label: str, base_url: str, api_key: str = "", timeout: float = 120.0, retries: int = 3):
        self.label, self.base_url, self.api_key = label, base_url.rstrip("/"), api_key
        self.timeout, self.retries = timeout, retries

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def chat(self, messages, tools=None, model="", temperature=0.3) -> dict:
        payload: dict = {"model": model, "messages": messages, "temperature": temperature, "stream": False}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        data = _post(f"{self.base_url}/chat/completions", payload, self._headers(), self.timeout, self.retries, self.label)
        return self.parse(data, self.label)

    @staticmethod
    def parse(data: dict, label: str = "model") -> dict:
        try:
            msg = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"Respons tidak valid dari {label}: {str(data)[:300]}")
        content = msg.get("content")
        if isinstance(content, list):  # beberapa provider mengembalikan potongan teks
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        u = data.get("usage") or {}
        return {"content": content or "", "tool_calls": msg.get("tool_calls") or [],
                "usage": {"in": int(u.get("prompt_tokens") or 0), "out": int(u.get("completion_tokens") or 0)}}

    def ping(self) -> str:
        if "generativelanguage.googleapis.com" in self.base_url:
            r = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": self.api_key}, timeout=10)
            r.raise_for_status()
            models = [m.get("name", "").replace("models/", "") for m in r.json().get("models", [])]
            return f"OK, {len(models)} model terdaftar: {', '.join(map(str, models[:8]))}"
        r = httpx.get(f"{self.base_url}/models", headers=self._headers(), timeout=10)
        r.raise_for_status()
        ids = [m.get("id") for m in r.json().get("data", [])]
        return f"OK, {len(ids)} model terdaftar: {', '.join(map(str, ids[:8]))}"


# ---------------------------------------------------------------- Anthropic Messages API (native)
class Anthropic:
    VERSION = "2023-06-01"

    def __init__(self, api_key: str, base_url: str = "https://api.anthropic.com", timeout: float = 180.0,
                 retries: int = 3, max_tokens: int = 4096):
        self.label, self.api_key, self.base_url = "Anthropic", api_key, base_url.rstrip("/")
        self.timeout, self.retries, self.max_tokens = timeout, retries, max_tokens

    @staticmethod
    def convert(messages: list[dict], tools: list[dict] | None) -> tuple[str, list[dict], list[dict]]:
        """Format OpenAI -> (system, messages, tools) Anthropic. Pesan berurutan dengan role sama digabung."""
        system: list[str] = []
        out: list[dict] = []

        def add(role: str, blocks: list[dict]) -> None:
            if not blocks:
                return
            if out and out[-1]["role"] == role:
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": role, "content": list(blocks)})

        for m in messages:
            role = m.get("role")
            if role == "system":
                system.append(m.get("content") or "")
            elif role == "user":
                add("user", [{"type": "text", "text": m.get("content") or "(kosong)"}])
            elif role == "assistant":
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                for c in m.get("tool_calls") or []:
                    fn = c.get("function", {})
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except ValueError:
                        args = {}
                    blocks.append({"type": "tool_use", "id": c.get("id") or "t", "name": fn.get("name", ""), "input": args})
                add("assistant", blocks or [{"type": "text", "text": "(kosong)"}])
            elif role == "tool":
                add("user", [{"type": "tool_result", "tool_use_id": m.get("tool_call_id") or "t",
                              "content": str(m.get("content") or "")}])
        if out and out[0]["role"] != "user":
            out.insert(0, {"role": "user", "content": [{"type": "text", "text": "(lanjutkan)"}]})
        atools = [{"name": t["function"]["name"], "description": t["function"].get("description", ""),
                   "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}}}
                  for t in tools or []]
        return "\n\n".join(system), out, atools

    @staticmethod
    def parse(data: dict) -> dict:
        if not isinstance(data, dict) or "content" not in data:
            raise LLMError(f"Respons tidak valid dari Anthropic: {str(data)[:300]}")
        text, calls = [], []
        for b in data.get("content") or []:
            if b.get("type") == "text":
                text.append(b.get("text", ""))
            elif b.get("type") == "tool_use":
                calls.append({"id": b.get("id", ""), "type": "function",
                              "function": {"name": b.get("name", ""), "arguments": json.dumps(b.get("input") or {}, ensure_ascii=False)}})
        u = data.get("usage") or {}
        return {"content": "".join(text), "tool_calls": calls,
                "usage": {"in": int(u.get("input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0),
                          "out": int(u.get("output_tokens") or 0)}}

    def chat(self, messages, tools=None, model="", temperature=0.3) -> dict:
        system, msgs, atools = self.convert(messages, tools)
        payload: dict = {"model": model, "max_tokens": self.max_tokens, "messages": msgs, "temperature": temperature}
        if system:
            payload["system"] = system
        if atools:
            payload["tools"] = atools
        headers = {"x-api-key": self.api_key, "anthropic-version": self.VERSION, "content-type": "application/json"}
        return self.parse(_post(f"{self.base_url}/v1/messages", payload, headers, self.timeout, self.retries, self.label))

    def ping(self) -> str:
        r = httpx.get(f"{self.base_url}/v1/models", headers={"x-api-key": self.api_key, "anthropic-version": self.VERSION}, timeout=10)
        r.raise_for_status()
        return f"OK, {len(r.json().get('data', []))} model"


# ---------------------------------------------------------------- router
@dataclass
class ProviderConfig:
    ninerouter_url: str = ""
    ninerouter_key: str = ""
    anthropic_key: str = ""
    anthropic_url: str = "https://api.anthropic.com"
    gemini_key: str = ""
    gemini_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    openai_key: str = ""
    openai_url: str = "https://api.openai.com/v1"
    default: str = ""          # penyedia untuk nama model tanpa awalan

    @classmethod
    def from_env(cls, ninerouter_url: str = "", ninerouter_key: str = "") -> "ProviderConfig":
        e = os.environ.get
        return cls(ninerouter_url=ninerouter_url, ninerouter_key=ninerouter_key,
                   anthropic_key=e("ANTHROPIC_API_KEY", ""), anthropic_url=e("ANTHROPIC_BASE_URL") or cls.anthropic_url,
                   gemini_key=e("GEMINI_API_KEY", ""), gemini_url=e("GEMINI_BASE_URL") or cls.gemini_url,
                   openai_key=e("OPENAI_API_KEY", ""), openai_url=e("OPENAI_BASE_URL") or cls.openai_url,
                   default=(e("LLM_DEFAULT_PROVIDER") or "").lower())


ALIASES = {"9router": "9router", "ninerouter": "9router", "router": "9router", "anthropic": "anthropic",
           "claude": "anthropic", "gemini": "gemini", "google": "gemini", "openai": "openai", "gpt": "openai"}


DEFAULT_PROVIDER_MODELS = {
    "gemini": "gemini-3.5-flash-lite",
    "anthropic": "claude-3-5-sonnet-latest",
    "openai": "gpt-4o-mini",
    "9router": "karyawan-ai",
}

GEMINI_MODEL_ALIASES = {
    "karyawan-ai": "gemini-3.5-flash-lite",
    "gemini-2.5-flash": "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.0-flash": "gemini-3.5-flash-lite",
    "gemini-2.0-flash-lite": "gemini-3.5-flash-lite",
    "gemini-1.5-flash": "gemini-3.5-flash-lite",
    "gemini-flash-latest": "gemini-3.5-flash-lite",
    "gemini-2.5-pro": "gemini-3.5-flash-lite",
    "gemini-1.5-pro": "gemini-3.5-flash-lite",
}


class LLM:
    """Router: pilih penyedia dari awalan model, coba rantai cadangan berurutan."""

    def __init__(self, base_url: str = "", api_key: str = "", providers: ProviderConfig | None = None, retries: int = 3):
        pc = providers or ProviderConfig(ninerouter_url=base_url, ninerouter_key=api_key)
        if base_url and not pc.ninerouter_url:
            pc.ninerouter_url, pc.ninerouter_key = base_url, api_key
        self.pc = pc
        self.base_url = pc.ninerouter_url   # kompatibilitas lama
        self.clients: dict[str, object] = {}
        if pc.ninerouter_url:
            self.clients["9router"] = OpenAICompat("9Router", pc.ninerouter_url, pc.ninerouter_key, retries=retries)
        if pc.anthropic_key:
            self.clients["anthropic"] = Anthropic(pc.anthropic_key, pc.anthropic_url, retries=retries)
        if pc.gemini_key:
            self.clients["gemini"] = OpenAICompat("Gemini", pc.gemini_url, pc.gemini_key, retries=retries)
        if pc.openai_key:
            self.clients["openai"] = OpenAICompat("OpenAI", pc.openai_url, pc.openai_key, retries=retries)

    def default_provider(self) -> str:
        d = ALIASES.get(self.pc.default, "")
        if d in self.clients:
            return d
        return next(iter(self.clients), "9router")

    def resolve(self, model: str) -> list[tuple[str, str]]:
        """'anthropic:x, gemini:y' -> [('anthropic','x'), ('gemini','y')]."""
        out = []
        for part in [p.strip() for p in (model or "").split(",") if p.strip()]:
            prov, sep, name = part.partition(":")
            if sep and prov.lower() in ALIASES:
                resolved_prov = ALIASES[prov.lower()]
                resolved_name = name.strip()
            else:
                resolved_prov = self.default_provider()
                resolved_name = part

            if not resolved_name or (resolved_name == "karyawan-ai" and resolved_prov != "9router"):
                resolved_name = DEFAULT_PROVIDER_MODELS.get(resolved_prov, resolved_name)

            if resolved_prov == "gemini" and resolved_name in GEMINI_MODEL_ALIASES:
                resolved_name = GEMINI_MODEL_ALIASES[resolved_name]

            out.append((resolved_prov, resolved_name))
        return out or [(self.default_provider(), DEFAULT_PROVIDER_MODELS.get(self.default_provider(), ""))]

    def chat(self, messages: list[dict], tools: list[dict] | None = None, model: str = "", temperature: float = 0.3) -> dict:
        errors = []
        for prov, name in self.resolve(model):
            client = self.clients.get(prov)
            if not client:
                errors.append(f"{prov}: belum dikonfigurasi (API key/URL kosong)")
                continue
            try:
                res = client.chat(messages, tools=tools, model=name, temperature=temperature)
                res["provider"], res["model"] = prov, name
                return res
            except LLMError as e:
                errors.append(f"{prov}:{name} -> {e}")
        raise LLMError("Semua penyedia gagal. " + " | ".join(errors))

    def ping(self) -> str:
        out = []
        for prov, c in self.clients.items():
            try:
                out.append(f"{prov}: {c.ping()}")
            except Exception as e:  # noqa: BLE001
                out.append(f"{prov}: GAGAL {type(e).__name__}: {str(e)[:120]}")
        return "; ".join(out) or "Tidak ada penyedia model yang dikonfigurasi."
