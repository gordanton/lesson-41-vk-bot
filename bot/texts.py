"""Тексты, которые бот показывает пользователю."""

from models.dialog import Dialog
from models.roles import get_role_title
from models.user import UserProfile


HELP_TEXT = (
    "Я AI-помощник. Можно вести несколько диалогов, у каждого своя история и свой режим.\n\n"
    "Как пользоваться:\n"
    "• просто напишите вопрос — отвечу в текущем диалоге;\n"
    "• «Новый диалог» — начать разговор с чистого листа;\n"
    "• «Список диалогов» — переключиться, переименовать или удалить;\n"
    "• «Сменить режим» — помощник, программист, преподаватель, бизнес или собеседник;\n"
    "• «Настройки» — модель и очистка истории.\n\n"
    "Режим действует только на текущий диалог."
)


def welcome_text(profile: UserProfile) -> str:
    dialog = profile.get_active_dialog()
    title = dialog.title if dialog else "Основной диалог"
    role = get_role_title(dialog.role) if dialog else "Обычный помощник"
    return (
        "Привет! Я AI-помощник во ВКонтакте.\n\n"
        f"Сейчас открыт диалог «{title}», режим: {role}.\n"
        "Напишите сообщение или выберите действие в меню."
    )


def status_text(profile: UserProfile, model_name: str) -> str:
    dialog = profile.get_active_dialog()
    if dialog is None:
        return "Активный диалог не найден."
    return (
        f"Текущий диалог: «{dialog.title}»\n"
        f"Режим: {get_role_title(dialog.role)}\n"
        f"Сообщений в памяти: {len(dialog.messages)}\n"
        f"Модель: {model_name}"
    )


def dialogs_list_text(profile: UserProfile) -> str:
    lines = ["Ваши диалоги:"]
    for index, dialog in enumerate(profile.dialogs, start=1):
        mark = " ← сейчас здесь" if dialog.id == profile.active_dialog_id else ""
        lines.append(
            f"{index}. {dialog.title} · {get_role_title(dialog.role)}{mark}"
        )
    lines.append("\nНажмите на название, чтобы переключиться.")
    return "\n".join(lines)


def dialog_switched_text(dialog: Dialog) -> str:
    return (
        f"Открыт диалог «{dialog.title}».\n"
        f"Режим: {get_role_title(dialog.role)}.\n"
        "Можно продолжать разговор."
    )
