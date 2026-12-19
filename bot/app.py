"""Сборка VKBottle-бота: лейблеры, ошибки, запуск Long Poll."""

import logging

from vkbottle import VKAPIError
from vkbottle.bot import Bot

from bot.container import container
from bot.handlers import labelers
from utils.logging import setup_logging

logger = logging.getLogger(__name__)


def create_bot() -> Bot:
    setup_logging(container.settings.log_level)
    bot = Bot(token=container.settings.vk_token)

    for labeler in labelers:
        bot.labeler.load(labeler)

    @bot.error_handler.register_error_handler(VKAPIError)
    async def vk_api_error_handler(error: VKAPIError) -> None:
        logger.error("Ошибка VK API [%s]: %s", error.code, error.error_msg)

    @bot.error_handler.register_undefined_error_handler
    async def undefined_error_handler(error: Exception) -> None:
        logger.exception("Необработанная ошибка: %s", error)

    return bot


def run() -> None:
    bot = create_bot()
    logger.info("Бот запущен. Модель: %s", container.ai.model_name)
    bot.run_forever()
