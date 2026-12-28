#!/usr/bin/env python3
"""Точка входа Telegram-бота."""
from __future__ import annotations

import time

from telebot.apihelper import ApiTelegramException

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


def _poll() -> None:
    """Запускает polling и переживает временные сетевые сбои."""
    while True:
        try:
            bot.infinity_polling(timeout=30, long_polling_timeout=30)
            logger.warning("Polling остановился, перезапускаю через 2 сек...")
        except KeyboardInterrupt:
            raise
        except ApiTelegramException as exc:
            if exc.error_code in (401, 404):
                logger.critical(
                    "Telegram отклонил токен или метод (%s). Проверь BOT_TOKEN.",
                    exc.error_code,
                )
                raise SystemExit(1) from exc
            logger.exception(
                "Ошибка Telegram API при polling, перезапуск через 5 сек"
            )
            time.sleep(5)
            continue
        except Exception:
            logger.exception("Ошибка polling, перезапуск через 5 сек")
            time.sleep(5)
            continue
        time.sleep(2)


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
    _poll()


if __name__ == "__main__":
    main()
