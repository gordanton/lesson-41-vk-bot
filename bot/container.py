"""Сборка зависимостей. Обработчики получают уже готовые сервисы."""

from dataclasses import dataclass

from config.settings import Settings, get_settings
from services.ai_service import AIService, GeminiProvider
from services.dialog_manager import DialogManager
from services.memory_manager import MemoryManager
from storage.json_storage import JsonStorage


@dataclass
class AppContainer:
    settings: Settings
    storage: JsonStorage
    memory: MemoryManager
    dialogs: DialogManager
    ai: AIService


def build_container() -> AppContainer:
    settings = get_settings()
    storage = JsonStorage(settings.users_dir)
    memory = MemoryManager(storage, settings.max_history_messages)
    dialogs = DialogManager(storage, memory, settings.max_dialogs)
    ai = AIService(GeminiProvider(settings))
    return AppContainer(
        settings=settings,
        storage=storage,
        memory=memory,
        dialogs=dialogs,
        ai=ai,
    )


container = build_container()
