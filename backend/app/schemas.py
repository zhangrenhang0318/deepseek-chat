import re
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

ModelName = Literal["deepseek-flash", "deepseek-v4-pro"]


def _iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


UtcDatetime = Annotated[datetime, PlainSerializer(_iso_utc, return_type=str)]

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]+$")


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6, max_length=72)

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        v = v.strip()
        if not USERNAME_RE.match(v):
            raise ValueError("用户名只能包含字母、数字、下划线和中文")
        return v


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: UtcDatetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=60)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=60)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("标题不能为空")
        return v


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    reasoning_content: str | None = None
    model: str | None = None
    server_tool_calls: list[Any] | None = None
    annotations: list[Any] | None = None
    created_at: UtcDatetime

    @classmethod
    def from_orm_message(cls, msg: Any) -> "MessageOut":
        extra = msg.extra or {}
        return cls(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            reasoning_content=msg.reasoning_content,
            model=extra.get("model"),
            server_tool_calls=extra.get("server_tool_calls"),
            annotations=extra.get("annotations"),
            created_at=msg.created_at,
        )


class ConversationDetailOut(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]


class SendMessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=32000)
    model: ModelName = "deepseek-flash"
    thinking: bool = False
    web_search: bool = False

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("消息内容不能为空")
        return v


class RegenerateIn(BaseModel):
    model: ModelName = "deepseek-flash"
    thinking: bool = False
    web_search: bool = False


class BalanceOut(BaseModel):
    currency: str
    total_balance: str
    is_available: bool = True
