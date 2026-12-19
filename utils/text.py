"""Проверки и нарезка текста под ограничения ВКонтакте."""


def is_blank(text: str | None) -> bool:
    return text is None or text.strip() == ""


def clip_text(text: str, limit: int) -> tuple[str, bool]:
    """Обрезает слишком длинное сообщение пользователя.

    Возвращает пару: итоговый текст и флаг «текст был обрезан».
    """

    cleaned = text.strip()
    if len(cleaned) <= limit:
        return cleaned, False
    return cleaned[:limit].rstrip() + "…", True


def split_vk_message(text: str, limit: int) -> list[str]:
    """Делит длинный ответ бота на части не длиннее лимита VK."""

    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    rest = text
    while rest:
        if len(rest) <= limit:
            chunks.append(rest)
            break

        cut = rest.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = rest.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit

        chunks.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()

    return chunks
