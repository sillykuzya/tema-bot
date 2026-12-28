"""Настройка логирования, не зависящая от Telegram-бота."""
from __future__ import annotations

import logging

from .config import LOG_LEVEL

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(levelname)s - %(message)s',
)

logger: logging.Logger = logging.getLogger('botapp')
