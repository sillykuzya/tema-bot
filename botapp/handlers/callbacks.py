"""Callback-обработчики выбора режима, ввода данных и генерации."""
from __future__ import annotations

import threading
import time

import telebot
from telebot import types

from ..config import is_mode_available
from ..formatting import ValidationError
from ..generation import generate_receipts
from ..keyboards import keep_keyboard, preview_keyboard, recipient_method_keyboard
from ..runtime import bot, logger
from ..state import Step, delete_state, get_state, set_state
from ..storage import History
from ..telegram_helpers import (
    is_private_callback,
    safe_answer_callback,
    safe_delete_message,
    safe_edit_message_text,
)
from .steps import preview_text

_generation_locks: dict[int, threading.Lock] = {}
_locks_guard = threading.Lock()


def _get_chat_lock(chat_id: int) -> threading.Lock:
    with _locks_guard:
        lock = _generation_locks.get(chat_id)
        if lock is None:
            lock = threading.Lock()
            _generation_locks[chat_id] = lock
        return lock


def register(telegram_bot: telebot.TeleBot) -> None:
    telegram_bot.callback_query_handler(
        func=lambda call: call.data in ('number', 'qr')
    )(handle_mode)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data in ("generate", "edit")
    )(preview_buttons)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "keep_phone"
    )(keep_phone_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "keep_name"
    )(keep_name_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data in ('ocr_upload', 'manual_input')
    )(handle_recipient_method)


def handle_mode(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return
    if not is_mode_available(call.data):
        safe_answer_callback(call.id, "❌ Этот режим недоступен")
        return
    state.set_mode(call.data)
    state.step = Step.RECIPIENT_METHOD
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        "Как хотите ввести данные получателя?",
        reply_markup=recipient_method_keyboard(),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def preview_buttons(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return

    if call.data == "edit":
        state.step = Step.EDIT_PHONE
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            f"📱 Текущий номер: {state.phone}\n\nВведите новый номер или нажмите «Оставить как есть»:",
            reply_markup=keep_keyboard("keep_phone"),
        )
        set_state(chat_id, state)
        safe_answer_callback(call.id)
        return

    try:
        mode, amount, phone, name = state.get_generation_data()
    except ValidationError:
        logger.exception("Недостаточно данных для генерации")
        safe_edit_message_text(chat_id, state.msg_id, "❌ произошла ошибка.")
        delete_state(chat_id)
        safe_answer_callback(call.id)
        return

    if not is_mode_available(mode.value):
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ Этот режим сейчас недоступен: не хватает шаблонов.",
        )
        delete_state(chat_id)
        safe_answer_callback(call.id)
        return

    lock = _get_chat_lock(chat_id)
    if not lock.acquire(blocking=False):
        safe_answer_callback(call.id, "⏳ Генерация уже идёт")
        return

    try:
        # генерация
        safe_edit_message_text(chat_id, state.msg_id, "⏳ Подготавливаю...")
        time.sleep(0.35)
        safe_edit_message_text(chat_id, state.msg_id, "📷 Создаю чек...")
        time.sleep(0.35)
        safe_edit_message_text(chat_id, state.msg_id, "✅ Почти готово...")
        time.sleep(0.25)

        try:
            photo1, photo2 = generate_receipts(
                mode.value,
                amount,
                phone,
                name,
            )

            bot.delete_message(chat_id, state.msg_id)
            bot.send_photo(chat_id, photo1)
            bot.send_photo(chat_id, photo2)

            History.save(chat_id, mode.value, amount, phone, name)
        except Exception:
            logger.exception("Ошибка при генерации чека")
            safe_edit_message_text(chat_id, state.msg_id, "❌ произошла ошибка.")
        finally:
            delete_state(chat_id)
    finally:
        lock.release()
        safe_answer_callback(call.id)


def keep_phone_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or state.step != Step.EDIT_PHONE:
        safe_answer_callback(call.id)
        return
    state.step = Step.EDIT_NAME
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"👤 Текущее имя: {state.name}\n\nВведите новое имя или нажмите «Оставить как есть»:",
        reply_markup=keep_keyboard("keep_name"),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def keep_name_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or state.step != Step.EDIT_NAME:
        safe_answer_callback(call.id)
        return
    state.step = Step.PREVIEW
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        preview_text(state),
        reply_markup=preview_keyboard(),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def handle_recipient_method(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return
    if call.data == 'ocr_upload':
        state.step = Step.OCR_WAIT
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "📤 Отправьте фото, на котором видны номер и имя.",
        )
    else:
        state.step = Step.PHONE
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "Введите номер телефона:",
        )
    set_state(chat_id, state)
    safe_answer_callback(call.id)
