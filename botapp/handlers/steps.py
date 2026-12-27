"""Обработка текстовых шагов диалога."""
from __future__ import annotations

from typing import Callable

from telebot import types

from ..formatting import ValidationError
from ..keyboards import keep_keyboard, preview_keyboard
from ..state import Step, UserState, set_state
from ..telegram_helpers import safe_edit_message_text


def preview_text(state: UserState) -> str:
    return (
        "📋 проверьте данные:\n\n"
        f"💰 сумма: {state.amount}\n"
        f"📱 номер: {state.phone}\n"
        f"👤 получатель: {state.name}"
    )


def handle_amount(
    message: types.Message,
    chat_id: int,
    state: UserState,
    text: str,
) -> None:
    try:
        state.set_amount(text)
    except ValidationError:
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ введите только цифры (например: 500 или 1500):",
        )
        return
    state.step = Step.PREVIEW
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        preview_text(state),
        reply_markup=preview_keyboard(),
    )
    set_state(chat_id, state)


def handle_phone(
    message: types.Message,
    chat_id: int,
    state: UserState,
    text: str,
) -> None:
    try:
        state.set_phone(text)
    except ValidationError:
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ неверный номер. Введите 9–12 цифр, оператор КР.",
        )
        return
    state.step = Step.NAME
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        "введите имя (например Александр М.):",
    )
    set_state(chat_id, state)


def handle_name(
    message: types.Message,
    chat_id: int,
    state: UserState,
    text: str,
) -> None:
    try:
        state.set_name(text)
    except ValidationError:
        safe_edit_message_text(chat_id, state.msg_id, "❌ введите имя:")
        return
    state.step = Step.AMOUNT
    safe_edit_message_text(chat_id, state.msg_id, "💰 Введите сумму:")
    set_state(chat_id, state)


def handle_edit_phone(
    message: types.Message,
    chat_id: int,
    state: UserState,
    text: str,
) -> None:
    try:
        state.set_phone(text)
    except ValidationError:
        safe_edit_message_text(
            chat_id,
            state.msg_id,
            "❌ неверный номер. Введите 9–12 цифр, оператор КР.",
        )
        return
    state.step = Step.EDIT_NAME
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        f"👤 Текущее имя: {state.name}\n\nВведите новое имя или нажмите «Оставить как есть»:",
        reply_markup=keep_keyboard("keep_name"),
    )
    set_state(chat_id, state)


def handle_edit_name(
    message: types.Message,
    chat_id: int,
    state: UserState,
    text: str,
) -> None:
    try:
        state.set_name(text)
    except ValidationError:
        safe_edit_message_text(chat_id, state.msg_id, "❌ введите имя:")
        return
    state.step = Step.PREVIEW
    safe_edit_message_text(
        chat_id,
        state.msg_id,
        preview_text(state),
        reply_markup=preview_keyboard(),
    )
    set_state(chat_id, state)


StepHandler = Callable[[types.Message, int, UserState, str], None]

STEP_HANDLERS: dict[Step, StepHandler] = {
    Step.AMOUNT: handle_amount,
    Step.PHONE: handle_phone,
    Step.NAME: handle_name,
    Step.EDIT_PHONE: handle_edit_phone,
    Step.EDIT_NAME: handle_edit_name,
}
