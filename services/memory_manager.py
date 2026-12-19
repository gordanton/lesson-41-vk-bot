"""Краткосрочная память: история сообщений активного диалога."""

from __future__ import annotations

import logging
from uuid import uuid4

from config.prompts import get_system_prompt
from models.dialog import Dialog
from models.message import ChatMessage, MessageRole, utc_now_iso
from models.roles import RoleId
from models.user import UserProfile
from storage.json_storage import JsonStorage

logger = logging.getLogger(__name__)


class MemoryManager:
    """Создаёт профиль, пишет историю и обрезает её до лимита."""

    def __init__(self, storage: JsonStorage, max_history_messages: int) -> None:
        self._storage = storage
        self._max_history_messages = max_history_messages

    async def get_or_create_user(self, user_id: int) -> UserProfile:
        async with self._storage.lock_for(user_id):
            profile = await self._storage.load(user_id)
            if profile is None:
                profile = self.build_new_profile(user_id)
                await self._storage.save(profile)
                logger.info("Создан профиль пользователя %s", user_id)
            elif not profile.dialogs or profile.get_active_dialog() is None:
                self.ensure_active_dialog(profile)
                await self._storage.save(profile)
            return profile

    async def save_user(self, profile: UserProfile) -> None:
        async with self._storage.lock_for(profile.user_id):
            await self._storage.save(profile)

    async def add_exchange(
        self,
        user_id: int,
        user_text: str,
        assistant_text: str,
    ) -> UserProfile:
        """Сохраняет пару «вопрос пользователя — ответ бота» в активный диалог."""

        async with self._storage.lock_for(user_id):
            profile = await self._storage.load(user_id)
            if profile is None:
                profile = self.build_new_profile(user_id)

            dialog = profile.get_active_dialog()
            if dialog is None:
                self.ensure_active_dialog(profile)
                dialog = profile.get_active_dialog()
            assert dialog is not None

            dialog.messages.append(ChatMessage(role=MessageRole.USER, content=user_text))
            dialog.messages.append(
                ChatMessage(role=MessageRole.ASSISTANT, content=assistant_text)
            )
            self._trim_history(dialog)
            dialog.updated_at = utc_now_iso()
            await self._storage.save(profile)
            return profile

    def build_context(self, dialog: Dialog) -> list[ChatMessage]:
        """Собирает context window: system prompt + последние сообщения диалога."""

        history = dialog.messages[-self._max_history_messages :]
        system_message = ChatMessage(
            role=MessageRole.SYSTEM,
            content=get_system_prompt(dialog.role),
        )
        return [system_message, *history]

    def _trim_history(self, dialog: Dialog) -> None:
        extra = len(dialog.messages) - self._max_history_messages
        if extra > 0:
            dialog.messages = dialog.messages[extra:]

    def build_new_profile(self, user_id: int) -> UserProfile:
        dialog = self._new_dialog(title="Основной диалог", role=RoleId.ASSISTANT)
        return UserProfile(
            user_id=user_id,
            dialogs=[dialog],
            active_dialog_id=dialog.id,
        )

    def ensure_active_dialog(self, profile: UserProfile) -> None:
        if not profile.dialogs:
            dialog = self._new_dialog(
                title="Основной диалог",
                role=profile.settings.default_role,
            )
            profile.dialogs.append(dialog)
            profile.active_dialog_id = dialog.id
            return
        profile.active_dialog_id = profile.dialogs[0].id

    @staticmethod
    def _new_dialog(title: str, role: RoleId) -> Dialog:
        return Dialog(id=uuid4().hex[:12], title=title, role=role)
