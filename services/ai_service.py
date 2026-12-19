"""Сервисный слой работы с нейросетью.

VK-обработчики сюда не заглядывают в детали Gemini.
Чтобы сменить модель, достаточно поменять GEMINI_MODEL в .env.
Чтобы подключить другого провайдера, достаточно новой реализации BaseAIProvider.
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from config.settings import Settings
from models.message import ChatMessage, MessageRole
from utils.errors import AI_FALLBACK_MESSAGE, NETWORK_ERROR_MESSAGE

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Ошибка генерации, текст уже безопасен для пользователя."""


class BaseAIProvider(ABC):
    """Контракт провайдера. Gemini сегодня, другая модель — завтра."""

    @abstractmethod
    async def generate(self, context: list[ChatMessage], user_message: str) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def model_name(self) -> str:
        raise NotImplementedError


class GeminiProvider(BaseAIProvider):
    """Gemini через ProxyAPI и официальный Google GenAI SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = genai.Client(
            api_key=settings.proxy_api_key,
            http_options=types.HttpOptions(
                base_url=settings.proxyapi_base_url,
                api_version=settings.proxyapi_api_version,
                timeout=settings.gemini_timeout_seconds * 1000,
            ),
        )

    @property
    def model_name(self) -> str:
        return self._settings.gemini_model

    async def generate(self, context: list[ChatMessage], user_message: str) -> str:
        system_prompt, history = self._split_context(context)
        contents = self._to_gemini_contents(history, user_message)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=self._settings.gemini_temperature,
            max_output_tokens=self._settings.gemini_max_output_tokens,
        )

        last_error: Exception | None = None
        attempts = self._settings.gemini_retry_count + 1

        for attempt in range(1, attempts + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._settings.gemini_model,
                    contents=contents,
                    config=config,
                )
                text = (response.text or "").strip()
                if not text:
                    raise AIServiceError(AI_FALLBACK_MESSAGE)
                return text
            except AIServiceError:
                raise
            except genai_errors.ClientError as error:
                logger.warning("Ошибка клиента Gemini: %s", error)
                raise AIServiceError(AI_FALLBACK_MESSAGE) from error
            except (genai_errors.ServerError, genai_errors.APIError, TimeoutError, OSError) as error:
                last_error = error
                logger.warning(
                    "Сбой Gemini, попытка %s/%s: %s",
                    attempt,
                    attempts,
                    error,
                )
                if attempt < attempts:
                    await asyncio.sleep(1.5 * attempt)
            except Exception as error:  # сеть, неожиданный ответ SDK
                last_error = error
                logger.exception("Неожиданная ошибка Gemini: %s", error)
                if attempt < attempts:
                    await asyncio.sleep(1.5 * attempt)

        if isinstance(last_error, (TimeoutError, OSError)):
            raise AIServiceError(NETWORK_ERROR_MESSAGE) from last_error
        raise AIServiceError(AI_FALLBACK_MESSAGE) from last_error

    def _split_context(
        self, context: list[ChatMessage]
    ) -> tuple[str, list[ChatMessage]]:
        system_prompt = ""
        history: list[ChatMessage] = []
        for item in context:
            if item.role == MessageRole.SYSTEM:
                system_prompt = item.content
            else:
                history.append(item)
        return system_prompt, history

    def _to_gemini_contents(
        self,
        history: list[ChatMessage],
        user_message: str,
    ) -> list[types.Content]:
        """Переводит наши роли в формат Gemini: user / model.

        Gemini ждёт чередование ролей, поэтому соседние сообщения одной роли склеиваем.
        """

        prepared: list[tuple[str, str]] = []
        for item in history:
            role = "user" if item.role == MessageRole.USER else "model"
            if prepared and prepared[-1][0] == role:
                prev_role, prev_text = prepared[-1]
                prepared[-1] = (prev_role, f"{prev_text}\n{item.content}")
            else:
                prepared.append((role, item.content))

        if prepared and prepared[-1][0] == "user":
            prev_role, prev_text = prepared[-1]
            prepared[-1] = (prev_role, f"{prev_text}\n{user_message}")
        else:
            prepared.append(("user", user_message))

        # История Gemini должна начинаться с реплики пользователя
        while prepared and prepared[0][0] != "user":
            prepared.pop(0)

        return [
            types.Content(role=role, parts=[types.Part.from_text(text=text)])
            for role, text in prepared
        ]


class AIService:
    """Центральная точка общения с моделью для остальных слоёв."""

    def __init__(self, provider: BaseAIProvider) -> None:
        self._provider = provider

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    async def reply(self, context: list[ChatMessage], user_message: str) -> str:
        return await self._provider.generate(context, user_message)
