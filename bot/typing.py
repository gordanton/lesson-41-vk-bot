"""Имитация набора текста, пока модель готовит ответ."""

from __future__ import annotations

import asyncio
import logging
from types import TracebackType

from vkbottle import API

logger = logging.getLogger(__name__)


class TypingIndicator:
    """Каждые несколько секунд обновляет статус «печатает».

    VK показывает его около 10 секунд, а Gemini может думать дольше.
    """

    def __init__(self, api: API, peer_id: int) -> None:
        self._api = api
        self._peer_id = peer_id
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> TypingIndicator:
        self._task = asyncio.create_task(self._loop())
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task

    async def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                await self._api.messages.set_activity(peer_id=self._peer_id, type="typing")
            except Exception as error:
                logger.debug("Не удалось показать статус набора: %s", error)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=4)
            except TimeoutError:
                continue
