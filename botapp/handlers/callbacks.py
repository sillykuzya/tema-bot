"""Callback-обработчики выбора режима, ввода данных и генерации."""
from __future__ import annotations

import math
import time

import telebot
from telebot import types

from ..config import available_modes, is_mode_available
from ..formatting import ValidationError
from ..generation import generate_receipts, get_chat_lock
from ..keyboards import (
    back_cancel_keyboard,
    edit_menu_keyboard,
    edit_mode_keyboard,
    keep_keyboard,
    preview_keyboard,
    recipient_method_keyboard,
)
from ..ratelimit import generation_limiter
from ..runtime import logger
from ..state import Step, UserState, delete_state, get_state, set_state
from ..storage import History
from ..telegram_helpers import (
    is_private_callback,
    safe_answer_callback,
    safe_delete_message,
    safe_edit_message_text,
    safe_send_message,
    safe_send_photo,
)
from .steps import preview_text


def register(telegram_bot: telebot.TeleBot) -> None:
    telegram_bot.callback_query_handler(
        func=lambda call: call.data in ('number', 'qr')
    )(handle_mode)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "generate"
    )(generate_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "edit"
    )(edit_menu_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "edit_phone"
    )(edit_phone_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "edit_name"
    )(edit_name_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "edit_amount"
    )(edit_amount_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "edit_mode"
    )(edit_mode_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "back_preview"
    )(back_preview_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "cancel_flow"
    )(cancel_flow_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "keep_phone"
    )(keep_phone_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data == "keep_name"
    )(keep_name_callback)
    telegram_bot.callback_query_handler(
        func=lambda call: call.data in ('ocr_upload', 'manual_input')
    )(handle_recipient_method)


def _show_preview(chat_id: int, state: UserState) -> bool:
    try:
        state.get_generation_data()
    except ValidationError:
        return False
    state.step = Step.PREVIEW
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        preview_text(state),
        reply_markup=preview_keyboard(),
    )
    set_state(chat_id, state)
    return True


def _rate_limit_text(retry_after: float) -> str:
    return f"⏳ Слишком часто. Повторите через {max(1, math.ceil(retry_after))} сек."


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
    try:
        state.set_mode(call.data)
    except ValidationError:
        safe_answer_callback(call.id, "❌ Некорректный режим")
        return
    if state.step == Step.EDIT_MODE:
        if not _show_preview(chat_id, state):
            safe_answer_callback(call.id)
            return
        safe_answer_callback(call.id)
        return
    state.step = Step.RECIPIENT_METHOD
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        "Как хотите ввести данные получателя?",
        reply_markup=recipient_method_keyboard(),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def edit_menu_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return
    try:
        state.get_generation_data()
    except ValidationError:
        safe_answer_callback(call.id, "❌ Данные ещё не заполнены")
        return
    state.step = Step.EDIT_MENU
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"{preview_text(state)}\n\n✏️ Что хотите изменить?",
        reply_markup=edit_menu_keyboard(),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def edit_phone_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or not state.phone:
        safe_answer_callback(call.id)
        return
    state.step = Step.EDIT_PHONE
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"📱 Текущий номер: {state.phone}\n\nВведите новый номер или нажмите «Оставить как есть»:",
        reply_markup=keep_keyboard("keep_phone"),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def edit_name_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or not state.name:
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


def edit_amount_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or state.amount is None:
        safe_answer_callback(call.id)
        return
    state.step = Step.EDIT_AMOUNT
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"💰 Текущая сумма: {state.amount}\n\nВведите новую сумму:",
        reply_markup=back_cancel_keyboard(),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def edit_mode_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state or state.mode is None:
        safe_answer_callback(call.id)
        return
    modes = available_modes()
    if not modes:
        safe_answer_callback(call.id, "❌ Нет доступных режимов")
        return
    state.step = Step.EDIT_MODE
    current = state.mode.value
    current_label = "QR" if current == "qr" else "номер"
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"🔄 Текущий тип перевода: {current_label}\n\nВыберите тип перевода:",
        reply_markup=edit_mode_keyboard(modes),
    )
    set_state(chat_id, state)
    safe_answer_callback(call.id)


def back_preview_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return
    if not _show_preview(chat_id, state):
        safe_answer_callback(call.id, "❌ Данные ещё не заполнены")
        return
    safe_answer_callback(call.id)


def cancel_flow_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_answer_callback(call.id)
        return
    safe_edit_message_text(chat_id, state.msg_id, "✅ генерация отменена.")
    delete_state(chat_id)
    safe_answer_callback(call.id)


def generate_callback(call: types.CallbackQuery) -> None:
    if not is_private_callback(call):
        safe_answer_callback(call.id)
        return
    chat_id = call.message.chat.id
    state = get_state(chat_id)
    if not state:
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

    lock = get_chat_lock(chat_id)
    if not lock.acquire(blocking=False):
        safe_answer_callback(call.id, "⏳ Генерация уже идёт")
        return

    try:
        retry_after = generation_limiter.try_acquire(chat_id)
        if retry_after is not None:
            safe_answer_callback(call.id, _rate_limit_text(retry_after))
            return

        safe_answer_callback(call.id, "⏳ Генерирую...")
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
        except Exception:
            logger.exception("Ошибка при генерации чека")
            safe_edit_message_text(chat_id, state.msg_id, "❌ произошла ошибка.")
            delete_state(chat_id)
            return

        safe_delete_message(chat_id, state.msg_id)
        sent1 = safe_send_photo(chat_id, photo1)
        sent2 = safe_send_photo(chat_id, photo2)
        if sent1 or sent2:
            History.save(chat_id, mode.value, amount, phone, name)
        if not (sent1 and sent2):
            if sent1 or sent2:
                safe_send_message(
                    chat_id,
                    "⚠️ Не удалось отправить часть чеков. Попробуйте ещё раз.",
                )
            else:
                safe_send_message(
                    chat_id,
                    "❌ Не удалось отправить чек. Попробуйте ещё раз.",
                )
        delete_state(chat_id)
    finally:
        lock.release()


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
    if not _show_preview(chat_id, state):
        safe_answer_callback(call.id, "❌ Данные ещё не заполнены")
        return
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
