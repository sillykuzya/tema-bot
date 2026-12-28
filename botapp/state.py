"""Модель состояния диалога пользователя и его валидация."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .formatting import (
    ValidationError,
    normalize_phone,
    validate_amount,
    validate_name,
)


class Step(str, Enum):
    CHOOSE = 'choose'
    RECIPIENT_METHOD = 'recipient_method'
    PHONE = 'phone'
    NAME = 'name'
    AMOUNT = 'amount'
    PREVIEW = 'preview'
    EDIT_MENU = 'edit_menu'
    EDIT_PHONE = 'edit_phone'
    EDIT_NAME = 'edit_name'
    EDIT_AMOUNT = 'edit_amount'
    EDIT_MODE = 'edit_mode'
    OCR_WAIT = 'ocr_wait'


class Mode(str, Enum):
    NUMBER = 'number'
    QR = 'qr'


@dataclass
class UserState:
    msg_id: int
    step: Step = Step.CHOOSE
    mode: Optional[Mode] = None
    amount: Optional[str] = None
    phone: Optional[str] = None
    name: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.step, Step):
            self.step = Step(self.step)
        if self.mode is not None and not isinstance(self.mode, Mode):
            self.mode = Mode(self.mode)
        if self.amount is not None:
            self.amount = validate_amount(self.amount)
        if self.phone is not None:
            self.set_phone(self.phone)
        if self.name is not None:
            self.name = validate_name(self.name)

    def set_mode(self, mode: str) -> None:
        try:
            self.mode = Mode(mode)
        except ValueError as exc:
            raise ValidationError("Некорректный режим") from exc

    def set_amount(self, text: str) -> None:
        self.amount = validate_amount(text)

    def set_phone(self, raw: str) -> None:
        phone = normalize_phone(raw)
        if phone is None:
            raise ValidationError("Некорректный номер")
        self.phone = phone

    def set_name(self, text: str) -> None:
        self.name = validate_name(text)

    def set_recipient(self, phone: str, name: str) -> None:
        normalized_phone = normalize_phone(phone)
        if normalized_phone is None:
            raise ValidationError("Некорректный номер")
        normalized_name = validate_name(name)
        self.phone = normalized_phone
        self.name = normalized_name

    def get_generation_data(self) -> tuple[Mode, str, str, str]:
        if (
            self.mode is None
            or self.amount is None
            or self.phone is None
            or self.name is None
        ):
            raise ValidationError("Недостаточно данных для генерации")
        return self.mode, self.amount, self.phone, self.name


user_states: dict[int, UserState] = {}


def get_state(chat_id: int) -> Optional[UserState]:
    return user_states.get(chat_id)


def set_state(chat_id: int, state: UserState) -> None:
    user_states[chat_id] = state


def delete_state(chat_id: int) -> None:
    user_states.pop(chat_id, None)
