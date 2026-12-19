"""Один независимый диалог пользователя."""

from pydantic import BaseModel, Field

from models.message import ChatMessage, utc_now_iso
from models.roles import RoleId


class Dialog(BaseModel):
    id: str
    title: str
    role: RoleId = RoleId.ASSISTANT
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    messages: list[ChatMessage] = Field(default_factory=list)
