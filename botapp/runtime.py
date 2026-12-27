"""Общий экземпляр бота и логгер."""
from __future__ import annotations

import logging

import telebot

from .config import LOG_LEVEL, TOKEN

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(levelname)s - %(message)s',
)

logger: logging.Logger = logging.getLogger(__name__)
bot: telebot.TeleBot = telebot.TeleBot(TOKEN)
