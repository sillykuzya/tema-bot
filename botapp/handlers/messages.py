"""Обработчики входящих фото и текста."""
from __future__ import annotations

import telebot
from telebot import types

from ..formatting import ValidationError, normalize_phone
from ..keyboards import recipient_method_keyboard
from ..ocr import OCRResult, OCRService
from ..runtime import bot, logger
from ..state import Step, get_state, set_state
from ..telegram_helpers import (
    is_private_message,
    safe_delete_message,
    safe_edit_message_text,
    safe_send_message,
)
from .commands import cancel_cmd
from .steps import STEP_HANDLERS

ocr_service = OCRService()


def register(telegram_bot: telebot.TeleBot) -> None:
    telegram_bot.message_handler(content_types=['photo'])(handle_photo)
    telegram_bot.message_handler(content_types=['text'])(handle_input)


def handle_photo(message: types.Message) -> None:
    if not is_private_message(message):
        return
    chat_id = message.chat.id
    state = get_state(chat_id)
    if not state or state.step != Step.OCR_WAIT:
        return

    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded = bot.download_file(file_info.file_path)
        result = ocr_service.recognize_recipient(downloaded)
    except Exception:
        logger.exception("Ошибка загрузки или распознавания фото")
        result = OCRResult()

    phone_ok = False
    if result.phone:
        normalized = normalize_phone(result.phone)
        if normalized:
            state.phone = normalized
            phone_ok = True

    name_ok = False
    if result.name:
        try:
            state.set_name(result.name)
            name_ok = True
        except ValidationError:
            logger.warning("OCR вернул имя, не прошедшее валидацию: %r", result.name)

    if phone_ok and name_ok:
        state.step = Step.AMOUNT
        confidence = result.confidence_percent
        prefix = "🔍 Распознано"
        if confidence > 0:
            prefix += f" (уверенность {confidence}%)"
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            f"{prefix}:\n\n📱 Номер: {state.phone}\n👤 Имя: {state.name}\n\n💰 Теперь введите сумму:",
        )
    elif phone_ok:
        # Номер распознан — подставляем его и просим только имя.
        state.step = Step.NAME
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            f"🔍 Распознан номер: {state.phone}\n\n"
            "👤 Введите имя (например: Александр М.):",
        )
    elif name_ok:
        # Имя распознано — просим номер, после чего сразу перейдём к сумме.
        state.step = Step.PHONE
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            f"🔍 Распознано имя: {state.name}\n\n"
            "📱 Введите номер телефона:",
        )
    else:
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ Не удалось распознать номер и/или имя.\n"
            "Попробуйте загрузить другое фото или введите данные вручную.",
        )
        state.step = Step.RECIPIENT_METHOD
        prompt_msg = safe_send_message(
            chat_id,
            "Как хотите ввести данные получателя?",
            reply_markup=recipient_method_keyboard(),
        )
        if prompt_msg is not None:
            state.msg_id = prompt_msg.message_id
    set_state(chat_id, state)
    safe_delete_message(chat_id, message.message_id)


def handle_input(message: types.Message) -> None:
    if not is_private_message(message):
        return
    chat_id = message.chat.id
    state = get_state(chat_id)
    if not state:
        return

    text = (message.text or "").strip()
    if text.lower() == "/cancel":
        cancel_cmd(message)
        return

    # Удаляем сообщение пользователя, чтобы не засорять чат
    safe_delete_message(chat_id, message.message_id)

    handler = STEP_HANDLERS.get(state.step)
    if handler is None:
        # Если шаг не обрабатывается (например, preview), игнорируем
        return
    try:
        handler(message, chat_id, state, text)
    except Exception:
        logger.exception("Ошибка обработки шага %s", state.step)
        safe_edit_message_text(chat_id, state.msg_id, "❌ произошла ошибка.")
