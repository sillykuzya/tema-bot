#!/usr/bin/env python3
"""Точка входа Telegram-бота."""
from __future__ import annotations

from botapp.config import (
    available_modes,
    check_files,
    format_missing_files,
    missing_all_mode_files,
)
from botapp.handlers import register_handlers
from botapp.layout import get_layout_profile
from botapp.runtime import bot, logger
from botapp.storage import History


def main() -> None:
    History.init()
    missing = check_files()
    if missing:
        logger.warning("%s", format_missing_files(missing))
    profile = get_layout_profile()
    logger.info("Профиль разметки: %s", profile.name)
    modes = available_modes()
    if modes:
        logger.info("Доступные режимы: %s", ", ".join(modes))
    else:
        logger.warning("%s", format_missing_files(missing_all_mode_files()))
    register_handlers(bot)
    logger.info("Бот запущен")
    bot.infinity_polling()


if __name__ == '__main__':
    main()
