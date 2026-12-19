"""Обработчики callback-кнопок: список диалогов, роли, настройки."""

from __future__ import annotations

import logging

from vkbottle import GroupEventType
from vkbottle.bot import BotLabeler, MessageEvent

from bot.container import container
from bot.texts import dialog_switched_text, dialogs_list_text, status_text
from keyboards.menus import (
    cancel_keyboard,
    confirm_clear_keyboard,
    dialogs_keyboard,
    main_menu_keyboard,
    roles_keyboard,
)
from models.roles import RoleId, get_role_title
from services.dialog_manager import DialogError
from utils.errors import GENERIC_ERROR_MESSAGE

logger = logging.getLogger(__name__)
callback_labeler = BotLabeler()


@callback_labeler.raw_event(GroupEventType.MESSAGE_EVENT, dataclass=MessageEvent)
async def handle_callback(event: MessageEvent) -> None:
    payload = event.payload or {}
    cmd = payload.get("cmd")
    user_id = event.user_id

    try:
        if cmd == "dialogs":
            await _show_dialogs(event, page=int(payload.get("page") or 0))
        elif cmd == "switch":
            await _switch_dialog(event, str(payload.get("id") or ""))
        elif cmd == "rename":
            await _ask_rename(event, str(payload.get("id") or ""))
        elif cmd == "delete":
            await _delete_dialog(event, str(payload.get("id") or ""), page=int(payload.get("page") or 0))
        elif cmd == "roles":
            await event.show_snackbar("Выберите режим")
            await event.send_message(
                "Выберите режим общения для текущего диалога.",
                keyboard=roles_keyboard(),
            )
        elif cmd == "set_role":
            await _set_role(event, str(payload.get("role") or ""))
        elif cmd == "clear_ask":
            await event.show_snackbar("Нужно подтверждение")
            await event.edit_message(
                "Очистить историю текущего диалога? Это нельзя отменить.",
                keyboard=confirm_clear_keyboard(),
            )
        elif cmd == "clear_yes":
            await _clear_history(event)
        elif cmd == "close":
            await event.show_snackbar("Закрыто")
            await event.edit_message("Меню закрыто. Можно продолжать переписку.")
        elif cmd == "settings":
            profile = await container.dialogs.get_profile(user_id)
            await event.show_snackbar("Настройки")
            await event.send_message(
                status_text(profile, container.ai.model_name),
                keyboard=main_menu_keyboard(),
            )
        else:
            await event.show_snackbar("Неизвестная кнопка")
    except DialogError as error:
        await event.show_snackbar("Не получилось")
        await event.send_message(str(error), keyboard=main_menu_keyboard())
    except Exception:
        logger.exception("Ошибка callback пользователя %s, payload=%s", user_id, payload)
        await event.send_message(GENERIC_ERROR_MESSAGE, keyboard=main_menu_keyboard())


async def _show_dialogs(event: MessageEvent, page: int) -> None:
    profile = await container.dialogs.get_profile(event.user_id)
    await event.show_snackbar("Список диалогов")
    await event.edit_message(
        dialogs_list_text(profile),
        keyboard=dialogs_keyboard(profile.dialogs, profile.active_dialog_id, page),
    )


async def _switch_dialog(event: MessageEvent, dialog_id: str) -> None:
    dialog = await container.dialogs.switch_dialog(event.user_id, dialog_id)
    await event.show_snackbar("Диалог открыт")
    await event.edit_message(dialog_switched_text(dialog))
    await event.send_message("Можно писать сообщение.", keyboard=main_menu_keyboard())


async def _ask_rename(event: MessageEvent, dialog_id: str) -> None:
    dialog = await container.dialogs.start_rename(event.user_id, dialog_id)
    await event.show_snackbar("Жду новое название")
    await event.send_message(
        f"Напишите новое название для диалога «{dialog.title}».\n"
        "Или нажмите «Отмена».",
        keyboard=cancel_keyboard(),
    )


async def _delete_dialog(event: MessageEvent, dialog_id: str, page: int) -> None:
    profile = await container.dialogs.delete_dialog(event.user_id, dialog_id)
    await event.show_snackbar("Диалог удалён")
    await event.edit_message(
        dialogs_list_text(profile),
        keyboard=dialogs_keyboard(profile.dialogs, profile.active_dialog_id, page),
    )


async def _set_role(event: MessageEvent, role_value: str) -> None:
    try:
        role_id = RoleId(role_value)
    except ValueError as error:
        raise DialogError("Неизвестный режим общения.") from error

    dialog = await container.dialogs.set_role(event.user_id, role_id)
    await event.show_snackbar("Режим обновлён")
    await event.edit_message(
        f"В диалоге «{dialog.title}» теперь режим «{get_role_title(dialog.role)}».\n"
        "Новый стиль начнёт действовать со следующего сообщения."
    )
    await event.send_message("Можно продолжать.", keyboard=main_menu_keyboard())


async def _clear_history(event: MessageEvent) -> None:
    dialog = await container.dialogs.clear_history(event.user_id)
    await event.show_snackbar("История очищена")
    await event.edit_message(f"История диалога «{dialog.title}» очищена.")
    await event.send_message("Можно начать разговор заново.", keyboard=main_menu_keyboard())
