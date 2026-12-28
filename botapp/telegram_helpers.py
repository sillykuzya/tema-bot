"""Безопасные обёртки над вызовами Telegram API."""
from __future__ import annotations

from typing import Any, Optional

from telebot import types

from .runtime import bot, logger


def is_private_message(message: types.Message) -> bool:
    return message.chat.type == 'private'


def is_private_callback(call: types.CallbackQuery) -> bool:
    message = call.message
    return message is not None and message.chat.type == 'private'


def safe_delete_message(chat_id: int, message_id: int) -> None:
    try:
        bot.delete_message(chat_id, message_id)
    except Exception:
        logger.debug(
            "Не удалось удалить сообщение %s в чате %s",
            message_id,
            chat_id,
            exc_info=True,
        )


def safe_edit_message_text(
    chat_id: int,
    message_id: int,
    text: str,
    **kwargs: Any,
) -> bool:
    try:
        bot.edit_message_text(text, chat_id, message_id, **kwargs)
        return True
    except Exception:
        logger.debug(
            "Не удалось отредактировать сообщение %s в чате %s",
            message_id,
            chat_id,
            exc_info=True,
        )
        return False


def safe_send_message(
    chat_id: int,
    text: str,
    **kwargs: Any,
) -> Optional[types.Message]:
    try:
        return bot.send_message(chat_id, text, **kwargs)
    except Exception:
        logger.exception("Не удалось отправить сообщение в чат %s", chat_id)
        return None


def safe_reply(
    message: types.Message,
    text: str,
    **kwargs: Any,
) -> Optional[types.Message]:
    try:
        return bot.reply_to(message, text, **kwargs)
    except Exception:
        logger.exception(
            "Не удалось ответить на сообщение %s",
            message.message_id,
        )
        return None


def safe_send_photo(chat_id: int, photo: Any, **kwargs: Any) -> bool:
    try:
        bot.send_photo(chat_id, photo, **kwargs)
        return True
    except Exception:
        logger.exception("Не удалось отправить фото в чат %s", chat_id)
        return False


def safe_answer_callback(callback_id: str, text: Optional[str] = None) -> None:
    try:
        if text is None:
            bot.answer_callback_query(callback_id)
        else:
            bot.answer_callback_query(callback_id, text=text)
    except Exception:
        logger.debug(
            "Не удалось ответить на callback %s",
            callback_id,
            exc_info=True,
        )
