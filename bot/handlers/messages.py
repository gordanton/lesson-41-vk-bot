"""Обработчики текстовых сообщений. Здесь нет вызовов Gemini напрямую."""

from __future__ import annotations

import logging

from vkbottle.bot import BotLabeler, Message

from bot.container import container
from bot.texts import HELP_TEXT, dialogs_list_text, status_text, welcome_text
from bot.typing import TypingIndicator
from keyboards.menus import (
    BTN_CANCEL,
    BTN_CHANGE_ROLE,
    BTN_DIALOG_LIST,
    BTN_HELP,
    BTN_NEW_DIALOG,
    BTN_SETTINGS,
    MAIN_MENU_TEXTS,
    dialogs_keyboard,
    main_menu_keyboard,
    roles_keyboard,
    settings_keyboard,
)
from models.roles import get_role_title
from services.ai_service import AIServiceError
from services.dialog_manager import DialogError
from utils.errors import EMPTY_MESSAGE_TEXT, GENERIC_ERROR_MESSAGE, TOO_LONG_NOTICE
from utils.text import clip_text, is_blank, split_vk_message

logger = logging.getLogger(__name__)
message_labeler = BotLabeler()
message_labeler.vbml_ignore_case = True


@message_labeler.private_message(text=["начать", "/start", "меню", BTN_HELP, "Начать"])
async def start_or_help(message: Message) -> None:
    user_id = _user_id(message)
    profile = await container.dialogs.get_profile(user_id)
    text = HELP_TEXT if (message.text or "").strip() == BTN_HELP else welcome_text(profile)
    await message.answer(text, keyboard=main_menu_keyboard())


@message_labeler.private_message(text=BTN_NEW_DIALOG)
async def new_dialog(message: Message) -> None:
    user_id = _user_id(message)
    try:
        dialog = await container.dialogs.create_dialog(user_id)
    except DialogError as error:
        await message.answer(str(error), keyboard=main_menu_keyboard())
        return

    await message.answer(
        f"Создал диалог «{dialog.title}». Режим: {get_role_title(dialog.role)}.\n"
        "Можно писать.",
        keyboard=main_menu_keyboard(),
    )


@message_labeler.private_message(text=BTN_DIALOG_LIST)
async def list_dialogs(message: Message) -> None:
    profile = await container.dialogs.get_profile(_user_id(message))
    await message.answer(
        dialogs_list_text(profile),
        keyboard=dialogs_keyboard(profile.dialogs, profile.active_dialog_id, page=0),
    )


@message_labeler.private_message(text=BTN_SETTINGS)
async def settings_menu(message: Message) -> None:
    profile = await container.dialogs.get_profile(_user_id(message))
    await message.answer(
        status_text(profile, container.ai.model_name),
        keyboard=settings_keyboard(),
    )


@message_labeler.private_message(text=BTN_CHANGE_ROLE)
async def change_role_menu(message: Message) -> None:
    profile = await container.dialogs.get_profile(_user_id(message))
    dialog = profile.get_active_dialog()
    current = get_role_title(dialog.role) if dialog else "не выбран"
    await message.answer(
        f"Сейчас режим: {current}.\nВыберите новый — он применится только к текущему диалогу.",
        keyboard=roles_keyboard(),
    )


@message_labeler.private_message(text=BTN_CANCEL)
async def cancel_pending(message: Message) -> None:
    await container.dialogs.cancel_pending(_user_id(message))
    await message.answer("Действие отменено.", keyboard=main_menu_keyboard())


@message_labeler.chat_message()
async def chat_not_supported(message: Message) -> None:
    await message.answer("Напишите мне в личные сообщения сообщества — так я смогу сохранить ваш диалог.")


@message_labeler.private_message()
async def chat_with_ai(message: Message) -> None:
    """Любой другой текст: либо переименование, либо вопрос к модели."""

    user_id = _user_id(message)
    raw_text = message.text or ""

    if _is_start_payload(message):
        profile = await container.dialogs.get_profile(user_id)
        await message.answer(welcome_text(profile), keyboard=main_menu_keyboard())
        return

    if is_blank(raw_text):
        await message.answer(EMPTY_MESSAGE_TEXT, keyboard=main_menu_keyboard())
        return

    profile = await container.dialogs.get_profile(user_id)
    if profile.pending_action and profile.pending_action.type == "rename_dialog":
        await _finish_rename(message, user_id, raw_text)
        return

    user_text, was_cut = clip_text(raw_text, container.settings.max_user_message_length)
    dialog = profile.get_active_dialog()
    if dialog is None:
        await message.answer(GENERIC_ERROR_MESSAGE, keyboard=main_menu_keyboard())
        return

    thinking = await message.answer("Бот думает...")
    context = container.memory.build_context(dialog)

    try:
        async with TypingIndicator(message.ctx_api, message.peer_id):
            answer = await container.ai.reply(context, user_text)
    except AIServiceError as error:
        await _replace_thinking(message, thinking.message_id, str(error))
        return
    except Exception:
        logger.exception("Сбой при ответе пользователю %s", user_id)
        await _replace_thinking(message, thinking.message_id, GENERIC_ERROR_MESSAGE)
        return

    if was_cut:
        answer = f"{TOO_LONG_NOTICE}\n\n{answer}"

    await container.memory.add_exchange(user_id, user_text, answer)
    await _send_answer(message, thinking.message_id, answer)


async def _finish_rename(message: Message, user_id: int, raw_text: str) -> None:
    if raw_text.strip() in MAIN_MENU_TEXTS:
        await container.dialogs.cancel_pending(user_id)
        await message.answer(
            "Переименование отменено. Нажмите нужную кнопку ещё раз.",
            keyboard=main_menu_keyboard(),
        )
        return

    profile = await container.dialogs.get_profile(user_id)
    pending = profile.pending_action
    if pending is None:
        return

    try:
        dialog = await container.dialogs.rename_dialog(user_id, pending.dialog_id, raw_text)
    except DialogError as error:
        await message.answer(str(error), keyboard=main_menu_keyboard())
        return

    await message.answer(
        f"Готово, диалог теперь называется «{dialog.title}».",
        keyboard=main_menu_keyboard(),
    )


async def _send_answer(message: Message, thinking_id: int | None, answer: str) -> None:
    chunks = split_vk_message(answer, container.settings.vk_message_limit)
    first, *rest = chunks
    await _replace_thinking(message, thinking_id, first)
    for chunk in rest:
        await message.answer(chunk, keyboard=main_menu_keyboard())


async def _replace_thinking(message: Message, thinking_id: int | None, text: str) -> None:
    keyboard = main_menu_keyboard()
    if thinking_id:
        try:
            await message.ctx_api.messages.edit(
                peer_id=message.peer_id,
                message_id=thinking_id,
                message=text,
                keyboard=keyboard,
            )
            return
        except Exception as error:
            logger.warning("Не удалось отредактировать сообщение «думает»: %s", error)
    await message.answer(text, keyboard=keyboard)


def _user_id(message: Message) -> int:
    if message.from_id is None:
        raise RuntimeError("Не удалось определить пользователя")
    return message.from_id


def _is_start_payload(message: Message) -> bool:
    payload = message.get_payload_json()
    if isinstance(payload, dict) and payload.get("command") == "start":
        return True
    return False
