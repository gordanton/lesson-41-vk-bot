"""Управление несколькими диалогами одного пользователя."""

from __future__ import annotations

import logging
from uuid import uuid4

from models.dialog import Dialog
from models.message import utc_now_iso
from models.roles import ROLE_TITLES, RoleId, get_role_title
from models.user import PendingAction, UserProfile
from services.memory_manager import MemoryManager
from storage.json_storage import JsonStorage

logger = logging.getLogger(__name__)


class DialogError(Exception):
    """Ошибка сценария диалогов, текст можно показать пользователю."""


class DialogManager:
    def __init__(
        self,
        storage: JsonStorage,
        memory: MemoryManager,
        max_dialogs: int,
    ) -> None:
        self._storage = storage
        self._memory = memory
        self._max_dialogs = max_dialogs

    async def create_dialog(self, user_id: int, title: str | None = None) -> Dialog:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            if len(profile.dialogs) >= self._max_dialogs:
                raise DialogError(
                    f"Можно хранить не больше {self._max_dialogs} диалогов. "
                    "Удалите ненужный и создайте новый."
                )

            number = len(profile.dialogs) + 1
            dialog = Dialog(
                id=uuid4().hex[:12],
                title=title or f"Диалог {number}",
                role=profile.settings.default_role,
            )
            profile.dialogs.append(dialog)
            profile.active_dialog_id = dialog.id
            profile.pending_action = None
            await self._storage.save(profile)
            logger.info("Пользователь %s создал диалог %s", user_id, dialog.id)
            return dialog

    async def switch_dialog(self, user_id: int, dialog_id: str) -> Dialog:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_dialog(dialog_id)
            if dialog is None:
                raise DialogError("Такого диалога уже нет. Откройте список ещё раз.")

            profile.active_dialog_id = dialog.id
            profile.pending_action = None
            await self._storage.save(profile)
            return dialog

    async def rename_dialog(self, user_id: int, dialog_id: str, new_title: str) -> Dialog:
        title = new_title.strip()
        if not title:
            raise DialogError("Название не должно быть пустым.")
        if len(title) > 40:
            raise DialogError("Название лучше сделать короче 40 символов.")

        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_dialog(dialog_id)
            if dialog is None:
                raise DialogError("Диалог не найден.")

            dialog.title = title
            dialog.updated_at = utc_now_iso()
            profile.pending_action = None
            await self._storage.save(profile)
            return dialog

    async def delete_dialog(self, user_id: int, dialog_id: str) -> UserProfile:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_dialog(dialog_id)
            if dialog is None:
                raise DialogError("Диалог уже удалён.")

            profile.dialogs = [item for item in profile.dialogs if item.id != dialog_id]
            if not profile.dialogs:
                # У пользователя всегда должен остаться хотя бы один диалог
                restored = Dialog(
                    id=uuid4().hex[:12],
                    title="Основной диалог",
                    role=profile.settings.default_role,
                )
                profile.dialogs.append(restored)
                profile.active_dialog_id = restored.id
            elif profile.active_dialog_id == dialog_id:
                profile.active_dialog_id = profile.dialogs[0].id

            profile.pending_action = None
            await self._storage.save(profile)
            return profile

    async def set_role(self, user_id: int, role_id: RoleId) -> Dialog:
        """Меняет роль только у текущего диалога."""

        if role_id not in ROLE_TITLES:
            raise DialogError("Неизвестный режим общения.")

        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_active_dialog()
            if dialog is None:
                raise DialogError("Сначала создайте диалог.")

            dialog.role = role_id
            dialog.updated_at = utc_now_iso()
            profile.pending_action = None
            await self._storage.save(profile)
            logger.info(
                "Пользователь %s сменил роль диалога %s на %s",
                user_id,
                dialog.id,
                role_id,
            )
            return dialog

    async def clear_history(self, user_id: int) -> Dialog:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_active_dialog()
            if dialog is None:
                raise DialogError("Активный диалог не найден.")

            dialog.messages = []
            dialog.updated_at = utc_now_iso()
            await self._storage.save(profile)
            return dialog

    async def start_rename(self, user_id: int, dialog_id: str) -> Dialog:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            dialog = profile.get_dialog(dialog_id)
            if dialog is None:
                raise DialogError("Диалог не найден.")

            profile.pending_action = PendingAction(type="rename_dialog", dialog_id=dialog_id)
            await self._storage.save(profile)
            return dialog

    async def cancel_pending(self, user_id: int) -> None:
        async with self._storage.lock_for(user_id):
            profile = await self._require_profile(user_id)
            profile.pending_action = None
            await self._storage.save(profile)

    async def get_profile(self, user_id: int) -> UserProfile:
        return await self._memory.get_or_create_user(user_id)

    def describe_dialog(self, dialog: Dialog) -> str:
        return f"{dialog.title} · {get_role_title(dialog.role)}"

    async def _require_profile(self, user_id: int) -> UserProfile:
        profile = await self._storage.load(user_id)
        if profile is None:
            # get_or_create берёт тот же lock, поэтому здесь создаём вручную через memory
            # нельзя: lock уже занят. Собираем профиль на месте.
            profile = self._memory.build_new_profile(user_id)
            await self._storage.save(profile)
        elif not profile.dialogs or profile.get_active_dialog() is None:
            self._memory.ensure_active_dialog(profile)
            await self._storage.save(profile)
        return profile
