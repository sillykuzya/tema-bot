"""Единая точка генерации пары изображений чека."""
from __future__ import annotations

import io

from .receipts import (
    make_number,
    make_number_details,
    make_qr,
    make_qr_details,
)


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
