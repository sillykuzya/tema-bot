"""Inline-клавиатуры."""
from __future__ import annotations

from telebot import types


MODE_LABELS: dict[str, str] = {
    'number': 'номер',
    'qr': 'QR',
}


def mode_keyboard(modes: list[str] | None = None) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    if modes is None:
        modes = list(MODE_LABELS)
    buttons = [
        types.InlineKeyboardButton(MODE_LABELS[mode], callback_data=mode)
        for mode in modes
        if mode in MODE_LABELS
    ]
    if buttons:
        markup.add(*buttons)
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
    markup.row(
        types.InlineKeyboardButton("💰 Сумма", callback_data="edit_amount"),
        types.InlineKeyboardButton("🔄 Тип перевода", callback_data="edit_mode")
    )
    markup.row(
        types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_flow")
    )
    return markup


def edit_menu_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("📱 Номер", callback_data="edit_phone"),
        types.InlineKeyboardButton("👤 Имя", callback_data="edit_name")
    )
    markup.row(
        types.InlineKeyboardButton("💰 Сумма", callback_data="edit_amount"),
        types.InlineKeyboardButton("🔄 Тип перевода", callback_data="edit_mode")
    )
    markup.row(
        types.InlineKeyboardButton("↩️ Назад", callback_data="back_preview"),
        types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_flow")
    )
    return markup


def edit_mode_keyboard(modes: list[str] | None = None) -> types.InlineKeyboardMarkup:
    markup = mode_keyboard(modes)
    markup.row(
        types.InlineKeyboardButton("↩️ Назад", callback_data="back_preview"),
        types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_flow")
    )
    return markup


def back_cancel_keyboard() -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("↩️ Назад", callback_data="back_preview"),
        types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_flow")
    )
    return markup


def keep_keyboard(callback_data: str) -> types.InlineKeyboardMarkup:
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("✅ Оставить как есть", callback_data=callback_data)
    )
    markup.row(
        types.InlineKeyboardButton("↩️ Назад", callback_data="back_preview"),
        types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_flow")
    )
    return markup
