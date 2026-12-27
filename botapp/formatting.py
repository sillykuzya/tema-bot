"""Преобразование и валидация пользовательского ввода."""
from __future__ import annotations

import re
from typing import Optional


class ValidationError(ValueError):
    """Ошибка валидации пользовательских данных."""


VALID_PREFIX_RANGES: tuple[range, ...] = (
    range(200, 206),  # 200-205
    range(220, 230),  # 220-229
    range(500, 510),  # 500-509
    range(550, 560),  # 550-559
    range(700, 710),  # 700-709
    range(750, 760),  # 750-759
    range(770, 780),  # 770-779
    range(990, 1000),  # 990-999
)

_AMOUNT_RE = re.compile(r'^\d+(?:\.\d+)?$')


def normalize_name(name: str) -> str:
    parts = name.strip().split()
    if not parts:
        return ""
    first = parts[0].capitalize()
    if len(parts) >= 2:
        initial = parts[1][0].upper() + "." if parts[1] else "А."
        return f"{first} {initial}"
    return first


def validate_name(name: str) -> str:
    """Нормализует и проверяет имя."""
    normalized = normalize_name(name)
    if not normalized or not any(ch.isalpha() for ch in normalized):
        raise ValidationError("Некорректное имя")
    return normalized


def validate_phone(phone: str) -> bool:
    digits = re.sub(r'\D', '', phone)
    if len(digits) != 12 or not digits.startswith('996'):
        return False
    prefix = int(digits[3:6])
    return any(prefix in r for r in VALID_PREFIX_RANGES)


def normalize_phone(raw: str) -> Optional[str]:
    """Очищает и приводит номер к формату 996XXXXXXXXX, валидирует."""
    raw = re.sub(r'[\s\-\(\)]', '', raw)
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 0:
        return None
    if digits.startswith('0'):
        digits = '996' + digits[1:]
    elif not digits.startswith('996') and len(digits) <= 10:
        digits = '996' + digits
    if len(digits) != 12:
        return None
    if validate_phone(digits):
        return digits
    return None


def validate_amount(amount_str: str) -> str:
    """Проверяет сумму и возвращает исходное значение без краевых пробелов."""
    cleaned = amount_str.replace(' ', '').replace(',', '.')
    if not cleaned or not _AMOUNT_RE.fullmatch(cleaned):
        raise ValidationError("Некорректная сумма")
    if float(cleaned) <= 0:
        raise ValidationError("Сумма должна быть больше нуля")
    return amount_str.strip()


def parse_amount(amount_str: str) -> float:
    """Преобразует сумму в число."""
    return float(amount_str.replace(' ', '').replace(',', '.'))


def format_amount(amount_str: str) -> str:
    """Преобразует сумму для отображения."""
    try:
        clean = parse_amount(amount_str)
    except ValueError:
        clean = 0
    if clean >= 1000:
        return f"{int(clean):,}".replace(',', ' ')
    return amount_str
