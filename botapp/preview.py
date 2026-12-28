"""CLI-предпросмотр чеков без запуска Telegram-бота.

Пример:
    python -m botapp.preview qr 500 996509509372 "Ноздреватых А."
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

from .config import check_files, format_missing_files, is_mode_available
from .formatting import ValidationError, normalize_name, normalize_phone, parse_amount, validate_amount
from .generation import generate_receipts
from .layout import LayoutProfileError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m botapp.preview",
        description="Рендерит пару чеков (основной и детали) в файлы.",
    )
    parser.add_argument("mode", choices=("number", "qr"), help="Тип перевода")
    parser.add_argument("amount", help="Сумма, например 500 или 1500.50")
    parser.add_argument("phone", help="Номер телефона, например 996509509372")
    parser.add_argument(
        "name",
        nargs="?",
        default=None,
        help="Имя получателя (обязательно для qr; для number по умолчанию «Иван И.»)",
    )
    parser.add_argument(
        "--out",
        default="previews",
        help="Папка для сохранения файлов (по умолчанию previews)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    missing = check_files()
    if missing:
        print(format_missing_files(missing))
        return 1
    if not is_mode_available(args.mode):
        print(f"❌ Режим {args.mode!r} недоступен: не хватает шаблонов.")
        return 1
    if args.mode == "qr" and not args.name:
        print("❌ Для режима qr нужно указать имя получателя.")
        return 2

    try:
        amount = validate_amount(args.amount)
        parse_amount(amount)
        phone = normalize_phone(args.phone)
        if phone is None:
            raise ValidationError("Некорректный номер")
        name = normalize_name(args.name or "Иван И.")
        if not name or not any(ch.isalpha() for ch in name):
            raise ValidationError("Некорректное имя")
    except ValidationError as exc:
        print(f"❌ {exc}")
        return 2

    try:
        receipts = generate_receipts(args.mode, amount, phone, name)
    except (LayoutProfileError, OSError, ValueError) as exc:
        print(f"❌ Ошибка генерации: {exc}")
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffixes = ("main", "details")
    for suffix, blob in zip(suffixes, receipts):
        path = out_dir / f"{args.mode}_{suffix}.jpg"
        path.write_bytes(blob.getvalue())
        print(f"Сохранено: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
