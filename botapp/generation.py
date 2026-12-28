"""Единая точка генерации пары изображений чека."""
from __future__ import annotations

import io
import threading

from .receipts import (
    make_number,
    make_number_details,
    make_qr,
    make_qr_details,
)

_generation_locks: dict[int, threading.Lock] = {}
_locks_guard = threading.Lock()


def get_chat_lock(chat_id: int) -> threading.Lock:
    """Возвращает блокировку генерации для конкретного чата."""
    with _locks_guard:
        lock = _generation_locks.get(chat_id)
        if lock is None:
            lock = threading.Lock()
            _generation_locks[chat_id] = lock
        return lock


def generate_receipts(
    mode: str,
    amount: str,
    phone: str,
    name: str,
) -> tuple[io.BytesIO, io.BytesIO]:
    if mode == "qr":
        return (
            make_qr(amount, phone, name),
            make_qr_details(amount, phone, name),
        )
    return (
        make_number(amount, phone),
        make_number_details(amount, phone, name),
    )
