"""Сообщение в истории диалога."""

from datetime import datetime, timezone
from enum import StrEnum

from pydantic import BaseModel, Field


class MessageRole(StrEnum):
    """Роли в нашем хранилище.

    В JSON пишем assistant, как в задании.
    В Gemini роль ответа модели называется model — это делает AIService.
    """

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: str = Field(default_factory=utc_now_iso)
