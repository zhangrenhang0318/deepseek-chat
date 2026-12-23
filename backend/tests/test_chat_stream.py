import json

import pytest

from app import deepseek
from app.deepseek import DeepSeekError


def _chunk(delta=None, finish_reason=None):
    return {"choices": [{"delta": delta or {}, "finish_reason": finish_reason}]}


def _fake_stream(chunks, captured=None, error=None):
    async def _gen(model, messages, thinking, web_search):
        if captured is not None:
            captured.update(
                model=model, messages=messages, thinking=thinking, web_search=web_search
            )
        if error is not None:
            raise error
        for chunk in chunks:
            yield chunk

    return _gen


def _read_sse(client, url, payload, headers):
    events = []
    with client.stream("POST", url, json=payload, headers=headers) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        for line in resp.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            events.append(json.loads(data))
    return events


def _new_conversation(client, headers):
    return client.post("/api/conversations", json={}, headers=headers).json()["id"]


def test_build_payload_thinking_and_tools():
    payload = deepseek.build_payload(
        "deepseek-v4-pro",
        [{"role": "user", "content": "hi"}],
        thinking=True,
        web_search=True,
    )
    assert payload["model"] == deepseek.get_settings().deepseek_pro_model
    assert payload["stream"] is True
    assert payload["thinking"] == {"type": "enabled"}
    assert payload["tools"] == [deepseek.WEB_SEARCH_TOOL]

    payload_off = deepseek.build_payload(
        "deepseek-flash", [], thinking=False, web_search=False
    )
    assert payload_off["model"] == deepseek.get_settings().deepseek_flash_model
    assert payload_off["thinking"] == {"type": "disabled"}
    assert "tools" not in payload_off


def test_model_credentials_mapping(monkeypatch):
    settings = deepseek.get_settings()
    monkeypatch.setattr(settings, "deepseek_flash_model", "flash-upstream")
    monkeypatch.setattr(settings, "deepseek_pro_model", "pro-upstream")
    monkeypatch.setattr(settings, "deepseek_flash_api_key", "flash-key")
    monkeypatch.setattr(settings, "deepseek_pro_api_key", "pro-key")
    monkeypatch.setattr(settings, "deepseek_api_key", "fallback-key")
    assert settings.model_credentials("deepseek-flash") == (
        "flash-upstream",
        "flash-key",
    )
    assert settings.model_credentials("deepseek-v4-pro") == ("pro-upstream", "pro-key")
    monkeypatch.setattr(settings, "deepseek_pro_api_key", "")
    assert settings.model_credentials("deepseek-v4-pro") == (
        "pro-upstream",
        "fallback-key",
    )


def test_parse_bing_rss():
    xml = (
        '<?xml version="1.0"?><rss><channel>'
        "<item><title>A &amp; B</title><link>https://a.example</link>"
        "<description>&lt;b&gt;摘要&lt;/b&gt; 内容</description></item>"
        "<item><title>Second</title><link>https://b.example</link>"
        "<description>desc</description></item>"
        "</channel></rss>"
    )
    items = deepseek._parse_bing_rss(xml, limit=1)
    assert items == [
        {"title": "A & B", "url": "https://a.example", "snippet": "摘要 内容"}
    ]
    assert deepseek._parse_bing_rss("not xml") == []


def test_send_message_streams_content_and_persists(client, auth_headers, monkeypatch):
    captured = {}
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream(
            [
                _chunk({"role": "assistant", "content": ""}),
                _chunk({"content": "你好"}),
                _chunk({"content": "，世界"}),
                _chunk({"content": "", "finish_reason": "stop"}),
            ],
            captured,
        ),
    )
    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "打个招呼吧",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": False,
        },
        auth_headers,
    )

    types = [e["type"] for e in events]
    assert types == ["title", "content", "content", "done"]
    assert "".join(e["delta"] for e in events if e["type"] == "content") == "你好，世界"
    done = events[-1]["message"]
    assert done["role"] == "assistant"
    assert done["content"] == "你好，世界"
    assert done["model"] == "deepseek-flash"

    assert captured["model"] == "deepseek-flash"
    assert captured["thinking"] is False
    assert captured["web_search"] is False
    assert captured["messages"] == [{"role": "user", "content": "打个招呼吧"}]

    detail = client.get(f"/api/conversations/{conv_id}", headers=auth_headers).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["conversation"]["title"] == "打个招呼吧"


def test_deep_thinking_streams_reasoning_and_saves_it(
    client, auth_headers, monkeypatch
):
    captured = {}
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream(
            [
                _chunk({"reasoning_content": "先想"}),
                _chunk({"reasoning_content": "一想"}),
                _chunk({"content": "答案"}),
            ],
            captured,
        ),
    )
    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "1+1",
            "model": "deepseek-flash",
            "thinking": True,
            "web_search": False,
        },
        auth_headers,
    )
    assert captured["thinking"] is True
    assert [e["type"] for e in events if e["type"] in ("reasoning", "content")] == [
        "reasoning",
        "reasoning",
        "content",
    ]
    done = events[-1]["message"]
    assert done["reasoning_content"] == "先想一想"
    assert done["content"] == "答案"

    detail = client.get(f"/api/conversations/{conv_id}", headers=auth_headers).json()
    assert detail["messages"][1]["reasoning_content"] == "先想一想"


def test_web_search_passes_tools_and_saves_extra(client, auth_headers, monkeypatch):
    captured = {}
    tool_calls = [{"index": 0, "calls": [{"id": "c1", "type": "deepseek_web_search"}]}]
    annotations = [
        {"type": "url_citation", "url_citation": {"url": "https://example.com"}}
    ]
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream(
            [
                _chunk({"content": "根据搜索"}),
                _chunk(
                    {
                        "content": "结果",
                        "annotations": annotations,
                        "server_tool_calls": tool_calls,
                    }
                ),
            ],
            captured,
        ),
    )
    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "今天新闻",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": True,
        },
        auth_headers,
    )
    assert captured["web_search"] is True
    done = events[-1]["message"]
    assert done["server_tool_calls"] == tool_calls
    assert done["annotations"] == annotations

    detail = client.get(f"/api/conversations/{conv_id}", headers=auth_headers).json()
    assert detail["messages"][1]["server_tool_calls"] == tool_calls


def test_multi_turn_sends_history_with_reasoning_and_tool_calls(
    client, auth_headers, monkeypatch
):
    tool_calls = [{"index": 0, "calls": []}]
    captured = {}
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream(
            [
                _chunk({"reasoning_content": "思考"}),
                _chunk({"content": "第一答"}),
                _chunk({"server_tool_calls": tool_calls}),
            ],
            captured,
        ),
    )
    conv_id = _new_conversation(client, auth_headers)
    _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "第一问",
            "model": "deepseek-flash",
            "thinking": True,
            "web_search": True,
        },
        auth_headers,
    )
    captured.clear()
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream([_chunk({"content": "第二答"})], captured),
    )
    _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "第二问",
            "model": "deepseek-v4-pro",
            "thinking": True,
            "web_search": True,
        },
        auth_headers,
    )
    assert captured["model"] == "deepseek-v4-pro"
    assert captured["messages"] == [
        {"role": "user", "content": "第一问"},
        {
            "role": "assistant",
            "content": "第一答",
            "reasoning_content": "思考",
            "server_tool_calls": tool_calls,
        },
        {"role": "user", "content": "第二问"},
    ]


def test_upstream_error_emits_error_event(client, auth_headers, monkeypatch):
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream([], error=DeepSeekError("DeepSeek API 错误（401）：invalid key")),
    )
    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "hi",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": False,
        },
        auth_headers,
    )
    assert [e["type"] for e in events] == ["title", "error"]
    assert "401" in events[1]["message"]
    detail = client.get(f"/api/conversations/{conv_id}", headers=auth_headers).json()
    assert [m["role"] for m in detail["messages"]] == ["user"]


def test_regenerate_replaces_last_assistant_message(client, auth_headers, monkeypatch):
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream([_chunk({"content": "旧答案"})]),
    )
    conv_id = _new_conversation(client, auth_headers)
    _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "问题",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": False,
        },
        auth_headers,
    )
    captured = {}
    monkeypatch.setattr(
        "app.deepseek.stream_chat",
        _fake_stream([_chunk({"content": "新答案"})], captured),
    )
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/regenerate",
        {"model": "deepseek-v4-pro", "thinking": False, "web_search": False},
        auth_headers,
    )
    assert events[-1]["type"] == "done"
    assert events[-1]["message"]["content"] == "新答案"
    assert captured["messages"] == [{"role": "user", "content": "问题"}]
    detail = client.get(f"/api/conversations/{conv_id}", headers=auth_headers).json()
    assert [(m["role"], m["content"]) for m in detail["messages"]] == [
        ("user", "问题"),
        ("assistant", "新答案"),
    ]


def test_regenerate_without_user_message_returns_400(client, auth_headers):
    conv_id = _new_conversation(client, auth_headers)
    resp = client.post(
        f"/api/conversations/{conv_id}/regenerate",
        json={"model": "deepseek-flash", "thinking": False, "web_search": False},
        headers=auth_headers,
    )
    assert resp.status_code == 400


def test_invalid_model_rejected(client, auth_headers):
    conv_id = _new_conversation(client, auth_headers)
    resp = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={
            "content": "hi",
            "model": "gpt-4",
            "thinking": False,
            "web_search": False,
        },
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_send_message_requires_ownership(client, auth_headers):
    conv_id = _new_conversation(client, auth_headers)
    other = client.post(
        "/api/auth/register", json={"username": "other", "password": "secret123"}
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    resp = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={
            "content": "hi",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": False,
        },
        headers=other_headers,
    )
    assert resp.status_code == 404


def test_balance_endpoint(client, auth_headers, monkeypatch):
    async def fake_balance():
        return {"currency": "CNY", "total_balance": "11.87", "is_available": True}

    monkeypatch.setattr("app.deepseek.get_balance", fake_balance)
    resp = client.get("/api/balance", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {
        "currency": "CNY",
        "total_balance": "11.87",
        "is_available": True,
    }


def test_balance_endpoint_error_returns_null(client, auth_headers, monkeypatch):
    async def fake_balance():
        raise DeepSeekError("bad key")

    monkeypatch.setattr("app.deepseek.get_balance", fake_balance)
    resp = client.get("/api/balance", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() is None


def test_balance_requires_auth(client):
    assert client.get("/api/balance").status_code == 401


def test_web_search_tool_call_loop(client, auth_headers, monkeypatch):
    calls = []

    async def fake_stream(model, messages, thinking, web_search):
        calls.append([dict(m) for m in messages])
        if len(calls) == 1:
            yield _chunk(
                {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "web_search", "arguments": ""},
                        }
                    ],
                }
            )
            yield _chunk(
                {
                    "tool_calls": [
                        {"index": 0, "function": {"arguments": '{"query": "北京天气"}'}}
                    ]
                }
            )
            yield _chunk({}, finish_reason="tool_calls")
        else:
            yield _chunk({"content": "根据搜索结果，北京今天晴。"})
            yield _chunk({}, finish_reason="stop")

    async def fake_search(query, limit=5):
        assert query == "北京天气"
        return [
            {"title": "北京天气", "url": "https://weather.example.com", "snippet": "晴"}
        ]

    monkeypatch.setattr("app.deepseek.stream_chat", fake_stream)
    monkeypatch.setattr("app.deepseek.web_search", fake_search)

    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "北京天气",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": True,
        },
        auth_headers,
    )
    search_events = [e for e in events if e["type"] == "search"]
    assert search_events == [{"type": "search", "query": "北京天气"}]
    done = events[-1]["message"]
    assert done["content"] == "根据搜索结果，北京今天晴。"
    assert (
        done["annotations"][0]["url_citation"]["url"] == "https://weather.example.com"
    )

    assert len(calls) == 2
    second = calls[1]
    assert second[-2]["role"] == "assistant"
    assert second[-2]["tool_calls"][0]["id"] == "call_1"
    assert second[-1]["role"] == "tool"
    assert second[-1]["tool_call_id"] == "call_1"
    assert "北京天气" in second[-1]["content"]


def test_web_search_without_tool_call_finishes_in_one_round(
    client, auth_headers, monkeypatch
):
    calls = []

    async def fake_stream(model, messages, thinking, web_search):
        calls.append(1)
        yield _chunk({"content": "直接回答"})
        yield _chunk({}, finish_reason="stop")

    monkeypatch.setattr("app.deepseek.stream_chat", fake_stream)
    conv_id = _new_conversation(client, auth_headers)
    events = _read_sse(
        client,
        f"/api/conversations/{conv_id}/messages",
        {
            "content": "你好",
            "model": "deepseek-flash",
            "thinking": False,
            "web_search": True,
        },
        auth_headers,
    )
    assert len(calls) == 1
    assert not any(e["type"] == "search" for e in events)
    assert events[-1]["message"]["content"] == "直接回答"


def test_balance_unsupported_returns_null(client, auth_headers, monkeypatch):
    async def fake_balance():
        raise DeepSeekError("模型服务错误（404）")

    monkeypatch.setattr("app.deepseek.get_balance", fake_balance)
    resp = client.get("/api/balance", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() is None
