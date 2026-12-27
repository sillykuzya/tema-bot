#!/usr/bin/env python3
"""Точка входа Telegram-бота."""
from __future__ import annotations

from botapp.config import check_files
from botapp.handlers import register_handlers
from botapp.layout import get_layout_profile
from botapp.runtime import bot, logger
from botapp.storage import History


def main() -> None:
    History.init()
    missing = check_files()
    if missing:
        logger.warning("Отсутствуют обязательные файлы: %s", ", ".join(missing))
    profile = get_layout_profile()
    logger.info("Профиль разметки: %s", profile.name)
    register_handlers(bot)
    logger.info("Бот запущен")
    bot.infinity_polling()


if __name__ == '__main__':
    main()
