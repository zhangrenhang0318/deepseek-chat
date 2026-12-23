import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import database, deepseek
from ..database import get_db
from ..deepseek import DeepSeekError
from ..models import Conversation, Message, User, utcnow
from ..schemas import MessageOut, RegenerateIn, SendMessageIn
from ..security import get_current_user
from .conversations import get_owned_conversation

logger = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/conversations", tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}

AUTO_TITLE = "新对话"


def sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def make_title(content: str) -> str:
    title = " ".join(content.split())
    return title[:24] if title else AUTO_TITLE


def build_upstream_messages(messages: list[Message]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for msg in messages:
        if msg.role == "user":
            result.append({"role": "user", "content": msg.content})
            continue
        if msg.role != "assistant":
            continue
        extra = msg.extra or {}
        if not msg.content and not extra.get("server_tool_calls"):
            continue
        item: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
        if msg.reasoning_content:
            item["reasoning_content"] = msg.reasoning_content
        if extra.get("server_tool_calls"):
            item["server_tool_calls"] = extra["server_tool_calls"]
        result.append(item)
    return result


def _save_assistant_message(
    conversation_id: int,
    content: str,
    reasoning_content: str,
    model: str,
    server_tool_calls: list[Any] | None,
    annotations: list[Any] | None,
) -> dict[str, Any] | None:
    if not content and not reasoning_content and not server_tool_calls:
        return None
    db = database.SessionLocal()
    try:
        extra: dict[str, Any] = {"model": model}
        if server_tool_calls:
            extra["server_tool_calls"] = server_tool_calls
        if annotations:
            extra["annotations"] = annotations
        message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            reasoning_content=reasoning_content or None,
            extra=extra,
        )
        db.add(message)
        conversation = db.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = utcnow()
        db.commit()
        db.refresh(message)
        return MessageOut.from_orm_message(message).model_dump(mode="json")
    finally:
        db.close()


MAX_TOOL_ROUNDS = 3


def _accumulate_tool_calls(
    acc: dict[int, dict[str, Any]], deltas: list[dict[str, Any]]
) -> None:
    for tc in deltas:
        index = int(tc.get("index", 0))
        entry = acc.setdefault(
            index,
            {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
        )
        if tc.get("id"):
            entry["id"] = tc["id"]
        if tc.get("type"):
            entry["type"] = tc["type"]
        fn = tc.get("function") or {}
        if fn.get("name") and not entry["function"]["name"]:
            entry["function"]["name"] = fn["name"]
        if fn.get("arguments"):
            entry["function"]["arguments"] += fn["arguments"]


async def _stream_answer(
    conversation_id: int,
    upstream_messages: list[dict[str, Any]],
    model: str,
    thinking: bool,
    web_search: bool,
) -> AsyncIterator[str]:
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    server_tool_calls: list[Any] | None = None
    annotations: list[Any] = []
    error_message: str | None = None
    saved: dict[str, Any] | None = None
    round_messages = list(upstream_messages)

    def add_annotation(title: str, url: str) -> None:
        if not url:
            return
        for item in annotations:
            if (
                isinstance(item, dict)
                and item.get("url_citation", {}).get("url") == url
            ):
                return
        annotations.append(
            {"type": "url_citation", "url_citation": {"title": title, "url": url}}
        )

    def persist() -> dict[str, Any] | None:
        try:
            return _save_assistant_message(
                conversation_id,
                "".join(content_parts),
                "".join(reasoning_parts),
                model,
                server_tool_calls,
                annotations or None,
            )
        except Exception:  # noqa: BLE001
            logger.exception("保存助手消息失败")
            return None

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            tool_calls_acc: dict[int, dict[str, Any]] = {}
            finish_reason: str | None = None
            async for chunk in deepseek.stream_chat(
                model, round_messages, thinking, web_search
            ):
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                delta = choice.get("delta") or {}
                reasoning = delta.get("reasoning_content")
                if reasoning:
                    reasoning_parts.append(reasoning)
                    yield sse({"type": "reasoning", "delta": reasoning})
                content = delta.get("content")
                if content:
                    content_parts.append(content)
                    yield sse({"type": "content", "delta": content})
                if delta.get("annotations"):
                    annotations.extend(delta["annotations"])
                if delta.get("server_tool_calls"):
                    server_tool_calls = delta["server_tool_calls"]
                if delta.get("tool_calls"):
                    _accumulate_tool_calls(tool_calls_acc, delta["tool_calls"])
                if choice.get("finish_reason"):
                    finish_reason = choice["finish_reason"]

            tool_calls = [tool_calls_acc[i] for i in sorted(tool_calls_acc)]
            if not (web_search and finish_reason == "tool_calls" and tool_calls):
                break

            round_messages.append(
                {"role": "assistant", "content": "", "tool_calls": tool_calls}
            )
            for call in tool_calls:
                fn_name = call["function"]["name"]
                try:
                    args = json.loads(call["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                query = str(args.get("query") or "").strip()
                yield sse({"type": "search", "query": query})
                results: list[dict[str, str]] = []
                if fn_name == "web_search" and query:
                    try:
                        results = await deepseek.web_search(query)
                    except Exception:  # noqa: BLE001
                        logger.exception("联网搜索失败")
                for item in results:
                    add_annotation(item.get("title", ""), item.get("url", ""))
                tool_payload: dict[str, Any] = {"query": query, "results": results}
                if not results:
                    tool_payload["note"] = "未搜索到相关结果，请基于已有知识谨慎回答"
                round_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(tool_payload, ensure_ascii=False),
                    }
                )
    except asyncio.CancelledError:
        saved = persist()
        raise
    except GeneratorExit:
        persist()
        raise
    except DeepSeekError as exc:
        error_message = str(exc)
    except httpx.HTTPError as exc:
        error_message = f"调用模型服务失败：{exc}"
    except Exception as exc:  # noqa: BLE001
        logger.exception("流式对话异常")
        error_message = f"服务器内部错误：{exc}"

    if saved is None and error_message is None:
        saved = persist()

    if error_message:
        yield sse({"type": "error", "message": error_message})
    if saved is not None:
        yield sse({"type": "done", "message": saved})
    yield "data: [DONE]\n\n"


@router.post("/{conversation_id}/messages")
def send_message(
    conversation_id: int,
    payload: SendMessageIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    conversation = get_owned_conversation(conversation_id, current_user, db)
    history = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.id)
        ).all()
    )
    is_first_message = not any(m.role == "user" for m in history)

    user_message = Message(
        conversation_id=conversation.id, role="user", content=payload.content
    )
    db.add(user_message)
    new_title: str | None = None
    if is_first_message and conversation.title == AUTO_TITLE:
        new_title = make_title(payload.content)
        conversation.title = new_title
    conversation.updated_at = utcnow()
    db.commit()
    db.refresh(user_message)
    history.append(user_message)

    upstream_messages = build_upstream_messages(history)

    async def generator() -> AsyncIterator[str]:
        if new_title:
            yield sse({"type": "title", "title": new_title})
        async for event in _stream_answer(
            conversation.id,
            upstream_messages,
            payload.model,
            payload.thinking,
            payload.web_search,
        ):
            yield event

    return StreamingResponse(
        generator(), media_type="text/event-stream", headers=SSE_HEADERS
    )


@router.post("/{conversation_id}/regenerate")
def regenerate(
    conversation_id: int,
    payload: RegenerateIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    conversation = get_owned_conversation(conversation_id, current_user, db)
    history = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.id)
        ).all()
    )
    last_user_index = next(
        (i for i in range(len(history) - 1, -1, -1) if history[i].role == "user"), None
    )
    if last_user_index is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="没有可重新生成的消息"
        )

    stale_ids = [m.id for m in history[last_user_index + 1 :] if m.role == "assistant"]
    if stale_ids:
        db.execute(delete(Message).where(Message.id.in_(stale_ids)))
    history = history[: last_user_index + 1]
    conversation.updated_at = utcnow()
    db.commit()

    upstream_messages = build_upstream_messages(history)

    async def generator() -> AsyncIterator[str]:
        async for event in _stream_answer(
            conversation.id,
            upstream_messages,
            payload.model,
            payload.thinking,
            payload.web_search,
        ):
            yield event

    return StreamingResponse(
        generator(), media_type="text/event-stream", headers=SSE_HEADERS
    )
