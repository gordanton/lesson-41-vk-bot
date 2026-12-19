"""JSON-хранилище: один файл на пользователя в папке users/."""

from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from pathlib import Path

import aiofiles

from models.user import UserProfile

logger = logging.getLogger(__name__)


class JsonStorage:
    """Асинхронное чтение и запись профилей.

    На каждого пользователя свой lock, чтобы два сообщения подряд
    не затёрли JSON друг друга.
    """

    def __init__(self, users_dir: Path) -> None:
        self._users_dir = users_dir
        self._locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._users_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, user_id: int) -> Path:
        return self._users_dir / f"{user_id}.json"

    def lock_for(self, user_id: int) -> asyncio.Lock:
        return self._locks[user_id]

    async def load(self, user_id: int) -> UserProfile | None:
        path = self._path_for(user_id)
        if not path.exists():
            return None

        try:
            async with aiofiles.open(path, "r", encoding="utf-8") as file:
                raw = await file.read()
            data = json.loads(raw)
            return UserProfile.model_validate(data)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            logger.exception("Не удалось прочитать профиль %s: %s", user_id, error)
            raise

    async def save(self, profile: UserProfile) -> None:
        path = self._path_for(profile.user_id)
        tmp_path = path.with_suffix(".json.tmp")
        payload = profile.model_dump(mode="json")
        text = json.dumps(payload, ensure_ascii=False, indent=2)

        async with aiofiles.open(tmp_path, "w", encoding="utf-8") as file:
            await file.write(text)

        # replace атомарен: файл либо старый, либо уже новый, без «половины»
        await asyncio.to_thread(tmp_path.replace, path)
