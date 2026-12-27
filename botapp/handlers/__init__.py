"""Явная регистрация всех обработчиков бота."""
from __future__ import annotations

import telebot

from . import callbacks, commands, history_callbacks, messages


def register_handlers(telegram_bot: telebot.TeleBot) -> None:
    commands.register(telegram_bot)
    callbacks.register(telegram_bot)
    history_callbacks.register(telegram_bot)
    messages.register(telegram_bot)
