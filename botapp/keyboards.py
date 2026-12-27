"""Inline-клавиатуры."""
from __future__ import annotations

from telebot import types


def mode_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("номер", callback_data="number"),
        types.InlineKeyboardButton("QR", callback_data="qr")
    )
    return markup


def recipient_method_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("📸 Загрузить фото", callback_data="ocr_upload"),
        types.InlineKeyboardButton("✏️ Ввести вручную", callback_data="manual_input")
    )
    return markup


def preview_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ Создать", callback_data="generate"),
        types.InlineKeyboardButton("✏️ Изменить", callback_data="edit")
    )
    return markup


def keep_keyboard(callback_data: str) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ Оставить как есть", callback_data=callback_data)
    )
    return markup
