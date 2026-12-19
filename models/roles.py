"""Идентификаторы и человекочитаемые названия ролей."""

from enum import StrEnum


class RoleId(StrEnum):
    ASSISTANT = "assistant"
    PROGRAMMER = "programmer"
    TEACHER = "teacher"
    BUSINESS = "business"
    FRIEND = "friend"


ROLE_TITLES: dict[RoleId, str] = {
    RoleId.ASSISTANT: "Обычный помощник",
    RoleId.PROGRAMMER: "Программист",
    RoleId.TEACHER: "Преподаватель",
    RoleId.BUSINESS: "Бизнес-консультант",
    RoleId.FRIEND: "Дружелюбный собеседник",
}


def get_role_title(role_id: RoleId) -> str:
    return ROLE_TITLES[role_id]
