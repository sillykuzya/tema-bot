"""Callback-обработчики истории генераций."""
from __future__ import annotations

from typing import Optional

import telebot
from telebot import types

from ..config import is_mode_available
from ..generation import generate_receipts
from ..runtime import bot, logger
from ..storage import History
from ..telegram_helpers import (
    is_private_callback,
    safe_answer_callback,
    safe_delete_message,
)
from .commands import history_cmd


def _parse_record_id(callback_data: Optional[str]) -> Optional[int]:
    if not callback_data:
        return None
    parts = callback_data.split('_')
    if len(parts) < 3:
        return None
    try:
        return int(parts[2])
    except ValueError:
        return None


def register(telegram_bot: telebot.TeleBot) -> None:
    telegram_bot.callback_query_handler(
        func=lambda call: (call.data or '').startswith('history_send_')
    )(history_send_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: (call.data or '').startswith('history_del_')
    )(history_del_callback)


def history_send_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    record_id = _parse_record_id(call.data)
    if record_id is None:
        safe_answer_callback(call.id, "❌ Запись не найдена")
        return

    row = History.get_record(record_id, chat_id)
    if not row:
        safe_answer_callback(call.id, "❌ Запись не найдена")
        return
    mode, amount, phone, name = row
    if not is_mode_available(mode):
        safe_answer_callback(call.id, "❌ Режим недоступен")
        try:
            bot.send_message(
                chat_id,
                "❌ Этот режим сейчас недоступен: не хватает шаблонов.",
            )
        except Exception:
            logger.exception("Не удалось отправить сообщение о недоступном режиме")
        return
    safe_answer_callback(call.id, "⏳ Генерирую...")
    bot.send_message(chat_id, "⏳ Подготавливаю чек по сохранённым данным...")
    try:
        photo1, photo2 = generate_receipts(mode, amount, phone, name)
        bot.send_photo(chat_id, photo1)
        bot.send_photo(chat_id, photo2)
    except Exception:
        logger.exception("Ошибка при генерации чека из истории")
        try:
            bot.send_message(chat_id, "❌ Ошибка при генерации чека.")
        except Exception:
            logger.exception("Не удалось отправить сообщение об ошибке")


def history_del_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    record_id = _parse_record_id(call.data)
    if record_id is None:
        safe_answer_callback(call.id, "❌ Запись не найдена")
        return
    History.delete_record(record_id, chat_id)
    safe_answer_callback(call.id, "✅ Запись удалена")
    safe_delete_message(chat_id, call.message.message_id)
    history_cmd(call.message)
