"""Общий экземпляр бота и логгер."""
from __future__ import annotations

import telebot

from .config import TOKEN
from .logging_setup import logger

if not TOKEN:
    raise ValueError("BOT_TOKEN не найден! Создай .env с BOT_TOKEN=...")

bot: telebot.TeleBot = telebot.TeleBot(TOKEN)

__all__ = ['bot', 'logger']
