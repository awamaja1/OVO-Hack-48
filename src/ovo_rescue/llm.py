"""OpenAI-compatible LLM client with Adaption AI primary, disk cache, and fallbacks."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

ADAPTION_BASE_URL = "https://api.prod.adaptionlabs.ai/api/v1"
DEFAULT_ADAPTION_MODEL = "deepseek-v4.1-flash-1017"
CACHE_PATH = Path(".cache/llm_cache.json")

THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _get_env(*names: str) -> str | None:
    for name in names:
        value = os.getenv(name)
        if value and value.strip():
            return value.strip()
    return None


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    base_url: str
    api_key: str
    model: str


@dataclass
class LLMResult:
    data: dict[str, Any]
    raw_text: str
    provider: str
    model: str
    latency_ms: int
    cached: bool = False


def get_provider_chain() -> list[ProviderConfig]:
    """Build ordered provider chain: Adaption AI primary, then optional free fallbacks."""
    chain: list[ProviderConfig] = []

    adaption_key = _get_env("ADAPTION_API_KEY", "adaption_labs_api_key")
    if adaption_key:
        chain.append(
            ProviderConfig(
                name="adaption_ai",
                base_url=_get_env("ADAPTION_BASE_URL") or ADAPTION_BASE_URL,
                api_key=adaption_key,
                model=_get_env("ADAPTION_MODEL") or DEFAULT_ADAPTION_MODEL,
            )
        )

    groq_key = _get_env("GROQ_API_KEY", "groq_ovo_hack_48_api_key")
    if groq_key:
        chain.append(
            ProviderConfig(
                name="groq",
                base_url="https://api.groq.com/openai/v1",
                api_key=groq_key,
                model=_get_env("GROQ_MODEL") or "qwen/qwen3-32b",
            )
        )

    gemini_key = _get_env("GEMINI_API_KEY", "google_studio_ovo_hack_48_api_key")
    if gemini_key:
        chain.append(
            ProviderConfig(
                name="google_ai_studio",
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                api_key=gemini_key,
                model=_get_env("GEMINI_MODEL") or "gemini-2.5-flash",
            )
        )

    openrouter_key = _get_env("OPENROUTER_API_KEY", "openrouter_api_key")
    if openrouter_key:
        chain.append(
            ProviderConfig(
                name="openrouter",
                base_url="https://openrouter.ai/api/v1",
                api_key=openrouter_key,
                model=_get_env("OPENROUTER_MODEL") or "qwen/qwen3-32b:free",
            )
        )

    return chain


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract a JSON object even if wrapped in <think> blocks or markdown fences."""
    cleaned = THINK_TAG_RE.sub("", text).strip()

    fence_match = CODE_FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        snippet = cleaned[start : end + 1]
        parsed = json.loads(snippet)
        if isinstance(parsed, dict):
            return parsed

    raise ValueError(f"Could not parse JSON object from model output (len={len(text)})")


def _load_cache(cache_path: Path = CACHE_PATH) -> dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(cache: dict[str, Any], cache_path: Path = CACHE_PATH) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def _cache_key(messages: list[dict[str, str]], model_hint: str, temperature: float) -> str:
    payload = json.dumps(
        {"model": model_hint, "temperature": temperature, "messages": messages},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _extract_adaption_text(response: Any) -> str:
    """Extract assistant text from an Adaption Responses API result."""
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text

    chunks: list[str] = []
    for item in getattr(response, "output", None) or []:
        item_type = getattr(item, "type", None) or (item.get("type") if isinstance(item, dict) else None)
        if item_type == "reasoning":
            continue
        content = getattr(item, "content", None)
        if content is None and isinstance(item, dict):
            content = item.get("content")
        if isinstance(content, str):
            chunks.append(content)
        elif isinstance(content, list):
            for part in content:
                text = getattr(part, "text", None)
                if text is None and isinstance(part, dict):
                    text = part.get("text")
                if isinstance(text, str):
                    chunks.append(text)
    return "\n".join(chunks).strip()


def _split_for_responses_api(
    messages: list[dict[str, str]],
) -> tuple[str | None, list[dict[str, str]]]:
    system_parts: list[str] = []
    input_items: list[dict[str, str]] = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("system", "developer"):
            system_parts.append(content)
        else:
            input_items.append({"role": role, "content": content})
    instructions = "\n\n".join(p for p in system_parts if p.strip()) or None
    return instructions, input_items


def _call_adaption_responses(
    cfg: ProviderConfig,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
) -> str:
    from adaption import Adaption

    client = Adaption(api_key=cfg.api_key)
    instructions, input_items = _split_for_responses_api(messages)
    kwargs: dict[str, Any] = {
        "model": cfg.model,
        "input": input_items,
        "temperature": temperature,
        "max_output_tokens": max_tokens,
    }
    if instructions:
        kwargs["instructions"] = instructions
    response = client.responses.create(**kwargs)
    return _extract_adaption_text(response)


def list_available_models(provider: ProviderConfig | None = None) -> list[str]:
    """List model IDs exposed by the primary Adaption AI (or given) endpoint."""
    target = provider
    if target is None:
        chain = get_provider_chain()
        if not chain:
            raise RuntimeError("No LLM API keys found in environment/.env")
        target = chain[0]

    if target.name == "adaption_ai":
        from adaption import Adaption

        client = Adaption(api_key=target.api_key)
        models = client.models.list()
        items = getattr(models, "data", None)
        if items is None:
            items = list(models)
        return sorted(m.id for m in items if getattr(m, "id", None))

    client = OpenAI(base_url=target.base_url, api_key=target.api_key, timeout=30.0)
    models = client.models.list()
    return sorted(m.id for m in models.data if getattr(m, "id", None))


def chat_json(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.1,
    max_tokens: int = 2048,
    use_cache: bool = True,
    cache_path: Path = CACHE_PATH,
    providers: list[ProviderConfig] | None = None,
) -> LLMResult:
    """Call the first working provider (Adaption SDK primary, OpenAI-compat fallbacks) and parse JSON."""
    chain = providers if providers is not None else get_provider_chain()
    if not chain:
        raise RuntimeError(
            "No LLM API keys configured. Set ADAPTION_API_KEY (or adaption_labs_api_key) in .env."
        )

    cache_k = _cache_key(messages, chain[0].model, temperature)
    if use_cache:
        cache = _load_cache(cache_path)
        if cache_k in cache:
            entry = cache[cache_k]
            return LLMResult(
                data=entry["data"],
                raw_text=entry.get("raw_text", ""),
                provider=entry["provider"],
                model=entry["model"],
                latency_ms=entry.get("latency_ms", 0),
                cached=True,
            )

    errors: list[str] = []
    for cfg in chain:
        start = time.perf_counter()
        try:
            last_parse_err: Exception | None = None
            raw_text = ""
            data: dict[str, Any] | None = None
            for attempt in range(2):
                if cfg.name == "adaption_ai":
                    raw_text = _call_adaption_responses(
                        cfg,
                        messages,
                        temperature=temperature if attempt == 0 else 0.0,
                        max_tokens=max_tokens,
                    )
                else:
                    client = OpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=90.0)
                    kwargs: dict[str, Any] = {
                        "model": cfg.model,
                        "messages": messages,
                        "temperature": temperature if attempt == 0 else 0.0,
                        "max_tokens": max_tokens,
                    }
                    # Try strict JSON mode first; fall back without response_format if provider rejects it.
                    try:
                        resp = client.chat.completions.create(
                            **kwargs,
                            response_format={"type": "json_object"},
                        )
                    except Exception as rf_exc:
                        msg = str(rf_exc).lower()
                        if "response_format" in msg or "json_object" in msg or "unsupported" in msg:
                            resp = client.chat.completions.create(**kwargs)
                        else:
                            raise
                    raw_text = resp.choices[0].message.content or ""

                try:
                    data = extract_json_object(raw_text)
                    break
                except (ValueError, json.JSONDecodeError) as parse_exc:
                    last_parse_err = parse_exc

            if data is None:
                raise ValueError(str(last_parse_err or "Model returned invalid JSON"))

            latency_ms = int((time.perf_counter() - start) * 1000)

            result = LLMResult(
                data=data,
                raw_text=raw_text,
                provider=cfg.name,
                model=cfg.model,
                latency_ms=latency_ms,
                cached=False,
            )
            if use_cache:
                cache = _load_cache(cache_path)
                cache[cache_k] = {
                    "data": result.data,
                    "raw_text": result.raw_text,
                    "provider": result.provider,
                    "model": result.model,
                    "latency_ms": result.latency_ms,
                }
                _save_cache(cache, cache_path)
            return result
        except Exception as exc:
            errors.append(f"{cfg.name} ({cfg.model}): {type(exc).__name__}: {exc}")

    raise RuntimeError("All LLM providers failed:\n" + "\n".join(errors))
