"""Настройки приложения. Все секреты читаются из .env через load_dotenv()."""

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator
import os


# Корень проекта: папка, где лежит bot.py
BASE_DIR = Path(__file__).resolve().parent.parent

# .env уже есть в проекте, создавать его не нужно
load_dotenv(BASE_DIR / ".env")


class Settings(BaseModel):
    """Единая точка конфигурации. Менять модель можно одной переменной GEMINI_MODEL."""

    vk_token: str = Field(min_length=1)
    proxy_api_key: str = Field(min_length=1)
    gemini_model: str = "gemini-3.8-flash"
    proxyapi_base_url: str = "https://api.proxyapi.ru"
    proxyapi_api_version: str = "v1beta"
    max_history_messages: int = 100
    max_user_message_length: int = 3500
    vk_message_limit: int = 4096
    max_dialogs: int = 10
    gemini_temperature: float = 0.7
    gemini_max_output_tokens: int = 2048
    gemini_timeout_seconds: int = 60
    gemini_retry_count: int = 2
    log_level: str = "INFO"
    users_dir: Path = BASE_DIR / "users"

    @field_validator("max_history_messages", "max_dialogs", "vk_message_limit")
    @classmethod
    def must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Значение должно быть больше нуля")
        return value


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Собирает настройки один раз при старте бота."""

    vk_token = _env("VK_TOKEN")
    proxy_api_key = _env("PROXY_API_KEY")
    if not vk_token or not proxy_api_key:
        raise RuntimeError(
            "В .env должны быть заданы VK_TOKEN и PROXY_API_KEY. "
            "Образец переменных лежит в файле EnvExample."
        )

    return Settings(
        vk_token=vk_token,
        proxy_api_key=proxy_api_key,
        gemini_model=_env("GEMINI_MODEL", "gemini-3.8-flash") or "gemini-3.8-flash",
        proxyapi_base_url=_env("PROXYAPI_BASE_URL", "https://api.proxyapi.ru")
        or "https://api.proxyapi.ru",
        proxyapi_api_version=_env("PROXYAPI_API_VERSION", "v1beta") or "v1beta",
        max_history_messages=int(_env("MAX_HISTORY_MESSAGES", "100") or 100),
        max_user_message_length=int(_env("MAX_USER_MESSAGE_LENGTH", "3500") or 3500),
        vk_message_limit=int(_env("VK_MESSAGE_LIMIT", "4096") or 4096),
        max_dialogs=int(_env("MAX_DIALOGS", "10") or 10),
        gemini_temperature=float(_env("GEMINI_TEMPERATURE", "0.7") or 0.7),
        gemini_max_output_tokens=int(_env("GEMINI_MAX_OUTPUT_TOKENS", "2048") or 2048),
        gemini_timeout_seconds=int(_env("GEMINI_TIMEOUT_SECONDS", "60") or 60),
        gemini_retry_count=int(_env("GEMINI_RETRY_COUNT", "2") or 2),
        log_level=(_env("LOG_LEVEL", "INFO") or "INFO").upper(),
    )
