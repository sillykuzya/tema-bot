"""Команды /start, /cancel, /history."""
from __future__ import annotations

import telebot
from telebot import types

from ..config import (
    available_modes,
    check_files,
    format_missing_files,
    missing_all_mode_files,
)
from ..keyboards import mode_keyboard
from ..state import Step, UserState, delete_state, get_state, set_state
from ..storage import History
from ..telegram_helpers import (
    is_private_message,
    safe_delete_message,
    safe_reply,
    safe_send_message,
)


def register(telegram_bot: telebot.TeleBot) -> None:
    telegram_bot.message_handler(commands=['start'])(start_cmd)
    telegram_bot.message_handler(commands=['cancel'])(cancel_cmd)
    telegram_bot.message_handler(commands=['history'])(history_cmd)


def start_cmd(message: types.Message) -> None:
    if not is_private_message(message):
        return
    chat_id = message.chat.id
    old = get_state(chat_id)
    if old:
        safe_delete_message(chat_id, old.msg_id)
    missing = check_files()
    if missing:
        safe_send_message(chat_id, format_missing_files(missing))
        return
    modes = available_modes()
    if not modes:
        safe_send_message(chat_id, format_missing_files(missing_all_mode_files()))
        return
    msg = safe_send_message(
        chat_id,
        "выберите тип перевода:",
        reply_markup=mode_keyboard(modes),
    )
    if msg is not None:
        set_state(chat_id, UserState(msg_id=msg.message_id, step=Step.CHOOSE))


def cancel_cmd(message: types.Message) -> None:
    if not is_private_message(message):
        return
    chat_id = message.chat.id
    state = get_state(chat_id)
    if not state:
        safe_reply(message, "❌ сейчас нет активного процесса.")
        return
    safe_delete_message(chat_id, state.msg_id)
    delete_state(chat_id)
    safe_reply(message, "✅ генерация отменена.")


def send_history(chat_id: int) -> None:
    rows = History.get_user_history(chat_id)
    if not rows:
        safe_send_message(chat_id, "📭 История пуста.")
        return
    text = "📜 **Ваши последние чеки (10):**\n\n"
    markup = types.InlineKeyboardMarkup(row_width=2)
    for row in rows:
        record_id, mode, amount, phone, name, ts = row
        short_name = name[:15] + '…' if len(name) > 15 else name
        label = f"{amount} сом | {phone} | {short_name}"
        markup.row(
            types.InlineKeyboardButton(label, callback_data=f"history_send_{record_id}"),
            types.InlineKeyboardButton("🗑", callback_data=f"history_del_{record_id}")
        )
    markup.row(
        types.InlineKeyboardButton(
            "🔁 Повторить последний",
            callback_data="history_last",
        ),
        types.InlineKeyboardButton(
            "🧹 Очистить историю",
            callback_data="history_clear",
        ),
    )
    safe_send_message(chat_id, text, reply_markup=markup, parse_mode='Markdown')


def history_cmd(message: types.Message) -> None:
    if not is_private_message(message):
        return
    send_history(message.chat.id)
