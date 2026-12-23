import asyncio
import html
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import get_settings

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "联网搜索：根据关键词检索互联网上的最新信息，返回若干条网页结果的标题、链接和摘要。"
            "当问题涉及实时新闻、最新数据或你不确定的事实时调用。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词，尽量简洁准确"},
            },
            "required": ["query"],
        },
    },
}


class DeepSeekError(Exception):
    """上游模型服务调用失败。"""


def _headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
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
    settings = get_settings()
    upstream_model, _ = settings.model_credentials(model)
    payload: dict[str, Any] = {
        "model": upstream_model,
        "messages": messages,
        "stream": True,
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if web_search:
        payload["tools"] = [WEB_SEARCH_TOOL]
    return payload


def _extract_error(status_code: int, body: bytes) -> str:
    try:
        data = json.loads(body.decode("utf-8"))
        error = data.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("code")
            if message:
                return f"模型服务错误（{status_code}）：{message}"
        elif isinstance(error, str) and error:
            return f"模型服务错误（{status_code}）：{error}"
        if data.get("message"):
            return f"模型服务错误（{status_code}）：{data['message']}"
    except (ValueError, AttributeError):
        pass
    return f"模型服务错误（{status_code}）"


async def stream_chat(
    model: str,
    messages: list[dict[str, Any]],
    thinking: bool,
    web_search: bool,
) -> AsyncIterator[dict[str, Any]]:
    """调用上游 Chat Completions 流式接口，逐块产出解析后的 JSON。"""
    settings = get_settings()
    upstream_model, api_key = settings.model_credentials(model)
    if not api_key:
        raise DeepSeekError("服务端未配置该模型的 API Key")
    payload = build_payload(model, messages, thinking, web_search)
    timeout = httpx.Timeout(connect=15.0, read=300.0, write=30.0, pool=15.0)
    # 容器内 DNS 偶发抖动时，在尚未产出任何内容前重试建立连接
    for attempt in range(3):
        started = False
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "POST",
                    _url("/chat/completions"),
                    json=payload,
                    headers=_headers(api_key),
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
                            started = True
                            yield chunk
            return
        except (httpx.ConnectError, httpx.ConnectTimeout):
            if started or attempt == 2:
                raise
            await asyncio.sleep(0.8 * (attempt + 1))


def _parse_bing_rss(xml_text: str, limit: int = 5) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    results: list[dict[str, str]] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        raw_snippet = item.findtext("description") or ""
        snippet = re.sub(r"<[^>]+>", "", html.unescape(raw_snippet)).strip()
        if title and url:
            results.append({"title": title, "url": url, "snippet": snippet[:300]})
        if len(results) >= limit:
            break
    return results


async def web_search(query: str, limit: int = 5) -> list[dict[str, str]]:
    """通过必应 RSS 执行联网搜索，返回标题/链接/摘要列表。"""
    settings = get_settings()
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    resp: httpx.Response | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                resp = await client.get(
                    settings.search_base_url,
                    params={"q": query, "format": "rss"},
                    headers=headers,
                )
            break
        except (httpx.ConnectError, httpx.ConnectTimeout):
            if attempt == 2:
                raise
            await asyncio.sleep(0.8 * (attempt + 1))
    if resp is None or resp.status_code != 200:
        raise DeepSeekError(f"联网搜索失败（{resp.status_code if resp else '未知'}）")
    return _parse_bing_rss(resp.text, limit)


async def get_balance() -> dict[str, Any]:
    settings = get_settings()
    _, api_key = settings.model_credentials("deepseek-flash")
    if not api_key:
        raise DeepSeekError("服务端未配置 API Key")
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(_url("/user/balance"), headers=_headers(api_key))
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
