"""Обработчики входящих фото и текста."""
from __future__ import annotations

import telebot
from telebot import types

from ..formatting import ValidationError
from ..keyboards import recipient_method_keyboard
from ..ocr import OCRService
from ..runtime import bot, logger
from ..state import Step, get_state, set_state
from ..telegram_helpers import (
    is_private_message,
    safe_delete_message,
    safe_edit_message_text,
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
        phone, name = ocr_service.parse_phone_name_from_image(downloaded)
    except Exception:
        logger.exception("Ошибка загрузки или распознавания фото")
        phone, name = None, None

    recognized = False
    if phone and name:
        try:
            state.set_recipient(phone, name)
            recognized = True
        except ValidationError:
            logger.warning("OCR вернул данные, не прошедшие валидацию")

    if recognized:
        state.step = Step.AMOUNT
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            f"🔍 Распознано:\n\n📱 Номер: {state.phone}\n👤 Имя: {state.name}\n\n💰 Теперь введите сумму:",
        )
    else:
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ Не удалось распознать номер и/или имя.\n"
            "Попробуйте загрузить другое фото или введите данные вручную.",
        )
        state.step = Step.RECIPIENT_METHOD
        try:
            prompt_msg = bot.send_message(
                chat_id,
                "Как хотите ввести данные получателя?",
                reply_markup=recipient_method_keyboard(),
            )
            state.msg_id = prompt_msg.message_id
        except Exception:
            logger.exception("Не удалось отправить сообщение с выбором способа ввода")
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
