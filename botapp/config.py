"""Настройки, пути, цвета, координаты и шрифты."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv
from PIL import ImageFont
import pytesseract

BASE_DIR: Path = Path(
    os.getenv('BOT_BASE_DIR', str(Path(__file__).resolve().parent.parent))
).resolve()
load_dotenv(BASE_DIR / '.env')

TOKEN: str = os.getenv('BOT_TOKEN', '')
if not TOKEN:
    raise ValueError("BOT_TOKEN не найден! Создай .env с BOT_TOKEN=...")

TERMUX_TESSERACT_CMD = '/data/data/com.termux/files/usr/bin/tesseract'
TERMUX_TESSDATA_PREFIX = '/data/data/com.termux/files/usr/share/tessdata'


def _default_tesseract_cmd() -> str:
    found = shutil.which('tesseract')
    if found:
        return found
    if os.path.exists(TERMUX_TESSERACT_CMD):
        return TERMUX_TESSERACT_CMD
    return '/usr/bin/tesseract'


def _default_tessdata_prefix(tesseract_cmd: str) -> str:
    candidates = [
        '/usr/share/tessdata',
        '/usr/local/share/tessdata',
        TERMUX_TESSDATA_PREFIX,
        str(Path(tesseract_cmd).resolve().parent.parent / 'share' / 'tessdata'),
    ]
    for candidate in candidates:
        if os.path.isdir(candidate) and any(
            name.endswith('.traineddata') for name in os.listdir(candidate)
        ):
            return candidate
    return '/usr/share/tessdata'


TESSERACT_CMD: str = os.getenv('TESSERACT_CMD') or _default_tesseract_cmd()
TESSDATA_PREFIX: str = (
    os.getenv('TESSDATA_PREFIX') or _default_tessdata_prefix(TESSERACT_CMD)
)
os.environ['TESSDATA_PREFIX'] = TESSDATA_PREFIX
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')


def _resolve_path(value: str) -> str:
    path = Path(value)
    if not path.is_absolute():
        path = BASE_DIR / path
    return str(path)


SCREENSHOTS_DIR: str = _resolve_path(os.getenv('SCREENSHOTS_DIR', 'screenshots'))
FONTS_DIR: str = _resolve_path(os.getenv('FONTS_DIR', 'fonts'))
HISTORY_DB_PATH: str = _resolve_path(os.getenv('HISTORY_DB_PATH', 'history.db'))
LAYOUT_DIR: str = _resolve_path(os.getenv('LAYOUT_DIR', 'layouts'))
LAYOUT_PROFILE: str = os.getenv('LAYOUT_PROFILE', 'default')

# Пути к файлам
INPUT_NUMBER: str = _resolve_path(
    os.getenv('INPUT_NUMBER', str(Path(SCREENSHOTS_DIR) / 'number.jpg'))
)
INPUT_NUMBER_DETAILS: str = _resolve_path(
    os.getenv('INPUT_NUMBER_DETAILS', str(Path(SCREENSHOTS_DIR) / 'number_details.jpg'))
)
INPUT_QR: str = _resolve_path(
    os.getenv('INPUT_QR', str(Path(SCREENSHOTS_DIR) / 'qr.jpg'))
)
INPUT_QR_DETAILS: str = _resolve_path(
    os.getenv('INPUT_QR_DETAILS', str(Path(SCREENSHOTS_DIR) / 'qr_details.jpg'))
)

# Шрифты
FREG: str = _resolve_path(
    os.getenv('FONT_FREG', str(Path(FONTS_DIR) / 'Roboto-Medium.ttf'))
)
FGILROY: str = _resolve_path(
    os.getenv('FONT_FGILROY', str(Path(FONTS_DIR) / 'gilroy-semibold.ttf'))
)
FSOM: str = _resolve_path(
    os.getenv('FONT_FSOM', str(Path(FONTS_DIR) / 'Inter-Medium.otf'))
)
FDET: str = _resolve_path(
    os.getenv('FONT_FDET', str(Path(FONTS_DIR) / 'Roboto-Regular.ttf'))
)

REQUIRED_FILES: list[str] = [
    FREG,
    FGILROY,
    FSOM,
    FDET,
]

MODE_FILES: dict[str, tuple[str, str]] = {
    'number': (INPUT_NUMBER, INPUT_NUMBER_DETAILS),
    'qr': (INPUT_QR, INPUT_QR_DETAILS),
}

# Цвета (используются как значения по умолчанию/для справки)
Color = tuple[int, int, int]

BG: Color = (29, 30, 35)
BG_DETAILS: Color = (29, 30, 35)
TEXT_AMOUNT: Color = (255, 255, 255)
TEXT_WHITE: Color = (245, 245, 247)
TEXT_DATE: Color = (148, 152, 161)
STATUS_BG: Color = (23, 24, 26)
DET_STATUS_BG: Color = (19, 20, 22)
STATUS_TXT: Color = (198, 198, 200)
NAV_BG: Color = (23, 24, 26)
DET_DATE: Color = (245, 245, 246)
DET_VALUE: Color = (245, 245, 246)
DET_NAME: Color = (245, 245, 246)
DET_AMOUNT: Color = (245, 245, 246)
DET_TICKET: Color = (245, 245, 246)
DET_ACCOUNT: Color = (245, 245, 246)

# Ленивая загрузка шрифтов по семейству и размеру
FONT_FILES: dict[str, str] = {
    'FREG': FREG,
    'FGILROY': FGILROY,
    'FSOM': FSOM,
    'FDET': FDET,
}
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(family: str, size: int) -> ImageFont.FreeTypeFont:
    """Возвращает шрифт по семейству и размеру, кэшируя результат."""
    key = (family, size)
    font = _FONT_CACHE.get(key)
    if font is None:
        try:
            path = FONT_FILES[family]
        except KeyError as exc:
            raise KeyError(f"Неизвестное семейство шрифтов: {family}") from exc
        font = ImageFont.truetype(path, size)
        _FONT_CACHE[key] = font
    return font


# Именованные координаты оставлены для обратной совместимости,
# актуальная разметка находится в layouts/default.json.
Box = tuple[int, int, int, int]


def layout_profile_path(
    profile_name: str | None = None,
    layout_dir: str | None = None,
) -> Path:
    """Возвращает путь к JSON-профилю разметки."""
    profile = Path(profile_name or LAYOUT_PROFILE)
    if profile.is_absolute():
        return profile
    if profile.suffix != '.json':
        profile = profile.with_name(f'{profile.name}.json')
    return Path(layout_dir or LAYOUT_DIR) / profile


def check_files() -> list[str]:
    """Возвращает список отсутствующих базовых файлов (шрифты и профиль)."""
    missing = [f for f in REQUIRED_FILES if not os.path.exists(f)]
    profile_path = layout_profile_path()
    if not profile_path.exists():
        missing.append(str(profile_path))
    return missing


def missing_mode_files(mode: str) -> list[str]:
    """Возвращает недостающие шаблоны для конкретного режима."""
    files = MODE_FILES.get(mode)
    if files is None:
        return []
    return [path for path in files if not os.path.exists(path)]


def is_mode_available(mode: str) -> bool:
    """Проверяет, есть ли полная пара шаблонов для режима."""
    return mode in MODE_FILES and not missing_mode_files(mode)


def available_modes() -> list[str]:
    """Возвращает режимы, для которых есть оба шаблона."""
    return [mode for mode in MODE_FILES if is_mode_available(mode)]


def missing_all_mode_files() -> list[str]:
    """Возвращает все недостающие шаблоны по всем режимам."""
    missing: list[str] = []
    for mode in MODE_FILES:
        missing.extend(missing_mode_files(mode))
    return missing


def _display_path(path: str) -> Path:
    raw = Path(path)
    try:
        return raw.relative_to(BASE_DIR)
    except ValueError:
        return raw


def format_missing_files(missing: list[str]) -> str:
    """Форматирует список отсутствующих файлов компактными группами."""
    if not missing:
        return ""
    groups: dict[str, list[str]] = {}
    for item in missing:
        rel = _display_path(item)
        parent = str(rel.parent)
        name = rel.name if parent != '.' else str(rel)
        groups.setdefault(parent if parent != '.' else '', []).append(name)

    lines: list[str] = ["⚠️ Не хватает файлов:"]
    for parent in sorted(groups):
        lines.append("")
        if parent:
            lines.append(f"📁 {parent}/")
            lines.extend(f"  • {name}" for name in groups[parent])
        else:
            lines.extend(f"• {name}" for name in groups[parent])
    lines.extend(["", "Добавь файлы в папку бота и снова отправь /start."])
    return "\n".join(lines)
