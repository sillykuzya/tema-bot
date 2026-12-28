"""Интерактивная офлайн-версия генератора чеков для консоли.

Не использует Telegram API и не требует BOT_TOKEN. Работает с теми же
шаблонами, шрифтами, разметкой и OCR, что и бот.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence

from .config import (
    available_modes,
    check_files,
    format_missing_files,
    is_mode_available,
    missing_all_mode_files,
)
from .formatting import (
    ValidationError,
    normalize_phone,
    validate_amount,
    validate_name,
)
from .generation import generate_receipts
from .layout import LayoutProfileError
from .ocr import OCRResult, OCRService

CANCEL_WORDS = frozenset({'0', 'отмена', 'cancel', 'q', 'quit', 'exit', 'выход'})
MODE_TITLES = {
    'number': 'Перевод по номеру',
    'qr': 'Перевод по QR',
}


class _CancelFlow(Exception):
    """Пользователь вернулся в главное меню."""


def _ask(prompt_text: str) -> str:
    value = input(prompt_text).strip()
    if value.lower() in CANCEL_WORDS:
        raise _CancelFlow
    return value


def _ask_yes_no(prompt_text: str, default: bool = True) -> bool:
    hint = "[Д/н]" if default else "[д/Н]"
    while True:
        raw = _ask(f"{prompt_text} {hint}: ").strip().lower()
        if raw == '':
            return default
        if raw in ('д', 'да', 'y', 'yes', '1'):
            return True
        if raw in ('н', 'нет', 'n', 'no'):
            return False
        print("❌ Введите «да» или «нет».")


def _prompt_phone() -> str:
    while True:
        raw = _ask("📱 Введите номер телефона (например 0555 123 456): ")
        phone = normalize_phone(raw)
        if phone is not None:
            return phone
        print("❌ неверный номер. Введите 9–12 цифр, оператор КР.")


def _prompt_name() -> str:
    while True:
        raw = _ask("👤 Введите имя (например Александр М.): ")
        try:
            return validate_name(raw)
        except ValidationError:
            print("❌ введите имя.")


def _prompt_amount() -> str:
    while True:
        raw = _ask("💰 Введите сумму (например 500 или 1500): ")
        try:
            return validate_amount(raw)
        except ValidationError:
            print("❌ введите только цифры (например: 500 или 1500):")


def _choose_ocr_method() -> bool:
    while True:
        print("\nКак ввести данные получателя?")
        print("  1. Ввести вручную")
        print("  2. Распознать из фото (OCR)")
        choice = _ask("Выберите способ [1/2]: ").strip().lower()
        if choice in ('1', 'вручную', 'manual'):
            return False
        if choice in ('2', 'ocr', 'фото'):
            return True
        print("❌ Введите 1 или 2.")


def _parts_from_ocr(result: OCRResult) -> tuple[Optional[str], Optional[str]]:
    phone: Optional[str] = None
    name: Optional[str] = None
    if result.phone:
        phone = normalize_phone(result.phone)
    if result.name:
        try:
            name = validate_name(result.name)
        except ValidationError:
            name = None
    return phone, name


def _read_ocr(ocr_service: OCRService) -> tuple[Optional[str], Optional[str]]:
    while True:
        raw = _ask("📷 Путь к фото или скриншоту: ").strip().strip('"\'')
        if not raw:
            print("❌ Путь не указан.")
            continue
        path = Path(raw).expanduser()
        if path.is_file():
            break
        print(f"❌ Файл не найден: {path}")

    print("⏳ Распознаю фото...")
    try:
        result = ocr_service.recognize_recipient(path.read_bytes())
    except OSError as exc:
        print(f"❌ Не удалось прочитать файл: {exc}")
        return None, None

    phone, name = _parts_from_ocr(result)
    if not phone and not name:
        print("❌ Не удалось распознать номер и имя.")
        return None, None

    print(f"🔍 Результат OCR (уверенность {result.confidence_percent}%):")
    print(f"  📱 Номер: {phone or 'не распознан'}")
    print(f"  👤 Имя: {name or 'не распознано'}")

    if _ask_yes_no("Использовать эти данные?"):
        return phone, name
    return None, None


def _unique_output_path(out_dir: Path, stem: str, suffix: str) -> Path:
    path = out_dir / f"{stem}_{suffix}.jpg"
    index = 2
    while path.exists():
        path = out_dir / f"{stem}_{suffix}_{index}.jpg"
        index += 1
    return path


def _generate_interactive(
    mode: str,
    out_dir: Path,
    ocr_service: OCRService,
) -> None:
    use_ocr = _choose_ocr_method()
    if use_ocr:
        phone, name = _read_ocr(ocr_service)
    else:
        phone, name = None, None

    if not phone:
        phone = _prompt_phone()
    if not name:
        name = _prompt_name()
    amount = _prompt_amount()

    print("\n📋 Проверьте данные:")
    print(f"  Тип: {MODE_TITLES[mode]}")
    print(f"  💰 Сумма: {amount}")
    print(f"  📱 Номер: {phone}")
    print(f"  👤 Получатель: {name}")

    if not _ask_yes_no("Создать чеки?"):
        print("Отменено.")
        return

    try:
        receipts = generate_receipts(mode, amount, phone, name)
    except (LayoutProfileError, OSError, ValueError) as exc:
        print(f"❌ Ошибка генерации: {exc}")
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{mode}_{stamp}"
    saved: list[Path] = []
    for suffix, blob in zip(('main', 'details'), receipts):
        path = _unique_output_path(out_dir, stem, suffix)
        path.write_bytes(blob.getvalue())
        saved.append(path)

    print("✅ Готово! Файлы сохранены:")
    for path in saved:
        print(f"  • {path}")


def run_console(out_dir: Path, ocr_service: Optional[OCRService] = None) -> int:
    if ocr_service is None:
        ocr_service = OCRService()

    available = set(available_modes())
    if not available:
        print(format_missing_files(missing_all_mode_files()))
        return 1

    print("=== Офлайн-генератор чеков ===")
    print("В подсказках ввода введите 0, чтобы вернуться в меню.")

    while True:
        print("\nВыберите тип перевода:")
        print(
            "  1. Перевод по номеру"
            + ("" if 'number' in available else " (недоступно)")
        )
        print(
            "  2. Перевод по QR"
            + ("" if 'qr' in available else " (недоступно)")
        )
        print("  0. Выход")
        raw = input("Ваш выбор: ").strip().lower()
        if raw in ('0', 'q', 'quit', 'exit', 'выход'):
            print("До выхода.")
            return 0
        if raw in ('1', 'number', 'номер'):
            mode = 'number'
        elif raw in ('2', 'qr'):
            mode = 'qr'
        else:
            print("❌ Введите 1, 2 или 0.")
            continue
        if not is_mode_available(mode):
            print("❌ Этот режим недоступен: не хватает шаблонов.")
            continue

        try:
            _generate_interactive(mode, out_dir, ocr_service)
        except _CancelFlow:
            print("↩️ Возврат в меню.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python offline.py",
        description="Офлайн-генератор чеков в консоли (без Telegram).",
    )
    parser.add_argument(
        "--out",
        default="offline_receipts",
        help="Папка для сохранения чеков (по умолчанию offline_receipts)",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    missing = check_files()
    if missing:
        print(format_missing_files(missing))
        return 1

    try:
        return run_console(Path(args.out))
    except (KeyboardInterrupt, EOFError):
        print("\nВыход.")
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
