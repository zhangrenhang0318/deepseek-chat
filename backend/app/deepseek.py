import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import get_settings


class DeepSeekError(Exception):
    """DeepSeek 上游调用失败。"""


def _headers() -> dict[str, str]:
    settings = get_settings()
    return {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }


def _url(path: str) -> str:
    return f"{get_settings().deepseek_base_url.rstrip('/')}{path}"


def build_payload(
    model: str,
    messages: list[dict[str, Any]],
    thinking: bool,
    web_search: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if web_search:
        payload["tools"] = [
            {"type": "deepseek_web_search"},
            {"type": "deepseek_read_url"},
        ]
    return payload


def _extract_error(status_code: int, body: bytes) -> str:
    try:
        data = json.loads(body.decode("utf-8"))
        message = data.get("error", {}).get("message") or data.get("message")
        if message:
            return f"DeepSeek API 错误（{status_code}）：{message}"
    except (ValueError, AttributeError):
        pass
    return f"DeepSeek API 错误（{status_code}）"


async def stream_chat(
    model: str,
    messages: list[dict[str, Any]],
    thinking: bool,
    web_search: bool,
) -> AsyncIterator[dict[str, Any]]:
    """调用 DeepSeek Chat Completions 流式接口，逐块产出解析后的 JSON。"""
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise DeepSeekError("服务端未配置 DEEPSEEK_API_KEY")
    payload = build_payload(model, messages, thinking, web_search)
    timeout = httpx.Timeout(connect=15.0, read=300.0, write=30.0, pool=15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream(
            "POST", _url("/chat/completions"), json=payload, headers=_headers()
        ) as resp:
            if resp.status_code != 200:
                body = await resp.aread()
                raise DeepSeekError(_extract_error(resp.status_code, body))
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if isinstance(chunk, dict):
                    yield chunk


async def get_balance() -> dict[str, Any]:
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise DeepSeekError("服务端未配置 DEEPSEEK_API_KEY")
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(_url("/user/balance"), headers=_headers())
    if resp.status_code != 200:
        raise DeepSeekError(_extract_error(resp.status_code, resp.content))
    data = resp.json()
    infos = data.get("balance_infos") or []
    info = infos[0] if infos else {}
    return {
        "currency": info.get("currency", "CNY"),
        "total_balance": str(info.get("total_balance", "0.00")),
        "is_available": bool(data.get("is_available", False)),
    }
