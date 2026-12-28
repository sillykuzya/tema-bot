"""Callback-обработчики истории генераций."""
from __future__ import annotations

import math
from typing import Optional

import telebot
from telebot import types

from ..config import is_mode_available
from ..generation import generate_receipts, get_chat_lock
from ..ratelimit import generation_limiter
from ..runtime import logger
from ..storage import History
from ..telegram_helpers import (
    is_private_callback,
    safe_answer_callback,
    safe_delete_message,
    safe_edit_message_text,
    safe_send_message,
    safe_send_photo,
)
from .commands import send_history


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
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == 'history_last'
    )(history_last_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == 'history_clear'
    )(history_clear_callback)


def _generate_from_history(
    call: types.CallbackQuery,
    chat_id: int,
    mode: str,
    amount: str,
    phone: str,
    name: str,
) -> None:
    if not is_mode_available(mode):
        safe_answer_callback(call.id, "❌ Режим недоступен")
        safe_send_message(
            chat_id,
            "❌ Этот режим сейчас недоступен: не хватает шаблонов.",
        )
        return

    lock = get_chat_lock(chat_id)
    if not lock.acquire(blocking=False):
        safe_answer_callback(call.id, "⏳ Генерация уже идёт")
        return

    try:
        retry_after = generation_limiter.try_acquire(chat_id)
        if retry_after is not None:
            safe_answer_callback(
                call.id,
                f"⏳ Слишком часто. Повторите через {max(1, math.ceil(retry_after))} сек.",
            )
            return
        safe_answer_callback(call.id, "⏳ Генерирую...")
        status_msg = safe_send_message(
            chat_id,
            "⏳ Подготавливаю чек по сохранённым данным...",
        )
        try:
            photo1, photo2 = generate_receipts(mode, amount, phone, name)
            sent1 = safe_send_photo(chat_id, photo1)
            sent2 = safe_send_photo(chat_id, photo2)
            if not (sent1 and sent2):
                if sent1 or sent2:
                    safe_send_message(
                        chat_id,
                        "⚠️ Не удалось отправить часть чеков. Попробуйте ещё раз.",
                    )
                else:
                    safe_send_message(
                        chat_id,
                        "❌ Ошибка при отправке чека. Попробуйте ещё раз.",
                    )
        except Exception:
            logger.exception("Ошибка при генерации чека из истории")
            safe_send_message(chat_id, "❌ Ошибка при генерации чека.")
        finally:
            if status_msg is not None:
                safe_delete_message(chat_id, status_msg.message_id)
    finally:
        lock.release()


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
    _generate_from_history(call, chat_id, mode, amount, phone, name)


def history_last_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    rows = History.get_user_history(chat_id, limit=1)
    if not rows:
        safe_answer_callback(call.id, "📭 История пуста")
        return
    _, mode, amount, phone, name, _ = rows[0]
    _generate_from_history(call, chat_id, mode, amount, phone, name)


def history_clear_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    deleted = History.clear_user_history(chat_id)
    if deleted:
        safe_answer_callback(call.id, "✅ История очищена")
    else:
        safe_answer_callback(call.id, "📭 История уже пуста")
    safe_edit_message_text(chat_id, call.message.message_id, "📭 История пуста.")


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
    send_history(chat_id)
