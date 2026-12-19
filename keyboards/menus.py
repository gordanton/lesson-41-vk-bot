"""Клавиатуры ВКонтакте. Все подписи на русском и понятны без инструкции."""

from vkbottle import Callback, Keyboard, KeyboardButtonColor, Text

from models.dialog import Dialog
from models.roles import ROLE_TITLES, RoleId

# Тексты кнопок главного меню. Их же ловят обработчики сообщений.
BTN_NEW_DIALOG = "Новый диалог"
BTN_DIALOG_LIST = "Список диалогов"
BTN_SETTINGS = "Настройки"
BTN_CHANGE_ROLE = "Сменить режим"
BTN_HELP = "Помощь"
BTN_CANCEL = "Отмена"

MAIN_MENU_TEXTS = {
    BTN_NEW_DIALOG,
    BTN_DIALOG_LIST,
    BTN_SETTINGS,
    BTN_CHANGE_ROLE,
    BTN_HELP,
    BTN_CANCEL,
    "Начать",
    "начать",
    "/start",
    "меню",
    "Меню",
}

DIALOGS_PER_PAGE = 2


def cancel_keyboard() -> str:
    return (
        Keyboard(one_time=False, inline=False)
        .add(Text(BTN_CANCEL), color=KeyboardButtonColor.NEGATIVE)
        .get_json()
    )


def main_menu_keyboard() -> str:
    """Постоянная клавиатура под полем ввода."""

    return (
        Keyboard(one_time=False, inline=False)
        .add(Text(BTN_NEW_DIALOG), color=KeyboardButtonColor.POSITIVE)
        .add(Text(BTN_DIALOG_LIST), color=KeyboardButtonColor.PRIMARY)
        .row()
        .add(Text(BTN_CHANGE_ROLE), color=KeyboardButtonColor.PRIMARY)
        .add(Text(BTN_SETTINGS), color=KeyboardButtonColor.SECONDARY)
        .row()
        .add(Text(BTN_HELP), color=KeyboardButtonColor.SECONDARY)
        .get_json()
    )


def roles_keyboard() -> str:
    """Выбор режима общения. Callback не засоряет чат служебным текстом."""

    keyboard = Keyboard(inline=True)
    roles = list(ROLE_TITLES.items())
    for index, (role_id, title) in enumerate(roles):
        if index > 0:
            keyboard.row()
        keyboard.add(
            Callback(title, payload={"cmd": "set_role", "role": role_id.value}),
            color=KeyboardButtonColor.PRIMARY
            if role_id != RoleId.ASSISTANT
            else KeyboardButtonColor.POSITIVE,
        )
    keyboard.row()
    keyboard.add(Callback("Закрыть", payload={"cmd": "close"}), color=KeyboardButtonColor.SECONDARY)
    return keyboard.get_json()


def settings_keyboard() -> str:
    return (
        Keyboard(inline=True)
        .add(
            Callback("Сменить режим", payload={"cmd": "roles"}),
            color=KeyboardButtonColor.PRIMARY,
        )
        .row()
        .add(
            Callback("Очистить историю", payload={"cmd": "clear_ask"}),
            color=KeyboardButtonColor.NEGATIVE,
        )
        .row()
        .add(Callback("Закрыть", payload={"cmd": "close"}), color=KeyboardButtonColor.SECONDARY)
        .get_json()
    )


def confirm_clear_keyboard() -> str:
    return (
        Keyboard(inline=True)
        .add(
            Callback("Да, очистить", payload={"cmd": "clear_yes"}),
            color=KeyboardButtonColor.NEGATIVE,
        )
        .add(
            Callback("Не надо", payload={"cmd": "close"}),
            color=KeyboardButtonColor.SECONDARY,
        )
        .get_json()
    )


def dialogs_keyboard(dialogs: list[Dialog], active_dialog_id: str | None, page: int) -> str:
    """Список диалогов с переключением, переименованием и удалением.

    Inline-клавиатура VK вмещает максимум 10 кнопок, поэтому показываем по 2 диалога на страницу.
    """

    total_pages = max(1, (len(dialogs) + DIALOGS_PER_PAGE - 1) // DIALOGS_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    start = page * DIALOGS_PER_PAGE
    chunk = dialogs[start : start + DIALOGS_PER_PAGE]

    keyboard = Keyboard(inline=True)
    for index, dialog in enumerate(chunk):
        if index > 0:
            keyboard.row()
        mark = "✓ " if dialog.id == active_dialog_id else ""
        label = _short_label(f"{mark}{dialog.title}")
        keyboard.add(
            Callback(label, payload={"cmd": "switch", "id": dialog.id, "page": page}),
            color=KeyboardButtonColor.POSITIVE
            if dialog.id == active_dialog_id
            else KeyboardButtonColor.PRIMARY,
        )
        keyboard.row()
        keyboard.add(
            Callback("Переименовать", payload={"cmd": "rename", "id": dialog.id}),
            color=KeyboardButtonColor.SECONDARY,
        )
        keyboard.add(
            Callback("Удалить", payload={"cmd": "delete", "id": dialog.id}),
            color=KeyboardButtonColor.NEGATIVE,
        )

    if total_pages > 1:
        keyboard.row()
        if page > 0:
            keyboard.add(
                Callback("Назад", payload={"cmd": "dialogs", "page": page - 1}),
                color=KeyboardButtonColor.SECONDARY,
            )
        if page < total_pages - 1:
            keyboard.add(
                Callback("Ещё", payload={"cmd": "dialogs", "page": page + 1}),
                color=KeyboardButtonColor.SECONDARY,
            )

    keyboard.row()
    keyboard.add(Callback("Закрыть", payload={"cmd": "close"}), color=KeyboardButtonColor.SECONDARY)
    return keyboard.get_json()


def _short_label(text: str, limit: int = 40) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"
