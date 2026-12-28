"""Профили разметки шаблонов и масштабирование координат."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import ImageFont

from .config import (
    Box,
    Color,
    LAYOUT_DIR,
    LAYOUT_PROFILE,
    get_font as load_font,
    layout_profile_path,
)

DETAIL_FIELDS: frozenset[str] = frozenset(
    {'date', 'phone', 'name', 'amount', 'ticket', 'account'}
)


class LayoutProfileError(ValueError):
    """Некорректный профиль разметки."""


@dataclass(frozen=True)
class FontSpec:
    family: str
    size: int


@dataclass(frozen=True)
class NavBarSpec:
    height: int
    x_margin: int
    x_step: int
    bright_threshold: int
    bright_pixels: int
    fill: Color


@dataclass(frozen=True)
class LeftTextSpec:
    x: int
    y: int
    font: str
    color: Color


@dataclass(frozen=True)
class CenteredTextSpec:
    y: int
    cx: int
    font: str
    color: Color


@dataclass(frozen=True)
class StatusBarSpec:
    box: Box
    background: Color
    time: LeftTextSpec


@dataclass(frozen=True)
class DrawingSpec:
    som_gap: int
    som_y_offset: int
    som_color: Color
    underline_y_offset: int
    underline_thickness: int
    underline_left_offset: int
    underline_right_offset: int


@dataclass(frozen=True)
class AmountSpec:
    low_number_box: Box
    low_qr_box: Box
    low_center_x: int
    low_y: int
    low_font: str
    low_color: Color
    high_box: Box
    high_center_x: int
    high_y: int
    high_font: str
    som_font: str
    erase_color: Color


@dataclass(frozen=True)
class CoverBoxSpec:
    box: Box
    color: Color


@dataclass(frozen=True)
class NumberMainSpec:
    phone_box: Box
    phone_text: CenteredTextSpec
    date_box: Box
    date_text: CenteredTextSpec
    cover_boxes: tuple[CoverBoxSpec, ...] = ()


@dataclass(frozen=True)
class QrMainSpec:
    name_box: Box
    name_text: CenteredTextSpec
    phone_box: Box
    phone_text: LeftTextSpec
    date_box: Box
    date_text: CenteredTextSpec


@dataclass(frozen=True)
class MainLayout:
    status: StatusBarSpec
    background: Color
    amount: AmountSpec
    number: NumberMainSpec
    qr: QrMainSpec


@dataclass(frozen=True)
class DetailFieldSpec:
    box: Box
    y: int
    rx: int
    font: str
    color: Color


@dataclass(frozen=True)
class DetailsLayout:
    status: StatusBarSpec
    background: Color
    fields: dict[str, DetailFieldSpec]


@dataclass(frozen=True)
class DetailsSections:
    number: DetailsLayout
    qr: DetailsLayout


@dataclass(frozen=True)
class LayoutProfile:
    name: str
    reference_width: int
    reference_height: int
    nav_bar: NavBarSpec
    drawing: DrawingSpec
    fonts: dict[str, FontSpec]
    main: MainLayout
    details: DetailsSections

    def scale_for(self, width: int) -> float:
        if self.reference_width <= 0:
            raise ValueError("reference_width должен быть больше нуля")
        return width / self.reference_width

    def get_font(self, name: str, scale: float) -> ImageFont.FreeTypeFont:
        spec = self.fonts[name]
        size = max(1, int(round(spec.size * scale)))
        return load_font(spec.family, size)


def scale_int(value: int, scale: float) -> int:
    return int(round(value * scale))


def scale_box(box: Box, scale: float) -> Box:
    return (
        scale_int(box[0], scale),
        scale_int(box[1], scale),
        scale_int(box[2], scale),
        scale_int(box[3], scale),
    )


def _as_color(raw: Any) -> Color:
    if not isinstance(raw, list) or len(raw) != 3:
        raise ValueError("Цвет должен быть массивом из трёх чисел")
    return (int(raw[0]), int(raw[1]), int(raw[2]))


def _as_box(raw: Any) -> Box:
    if not isinstance(raw, list) or len(raw) != 4:
        raise ValueError("Область должна быть массивом из четырёх чисел")
    return (int(raw[0]), int(raw[1]), int(raw[2]), int(raw[3]))


def _parse_fonts(raw: dict[str, Any]) -> dict[str, FontSpec]:
    return {
        name: FontSpec(family=str(spec['family']), size=int(spec['size']))
        for name, spec in raw.items()
    }


def _parse_left_text(raw: dict[str, Any]) -> LeftTextSpec:
    return LeftTextSpec(
        x=int(raw['x']),
        y=int(raw['y']),
        font=str(raw['font']),
        color=_as_color(raw['color']),
    )


def _parse_centered_text(raw: dict[str, Any]) -> CenteredTextSpec:
    return CenteredTextSpec(
        y=int(raw['y']),
        cx=int(raw['cx']),
        font=str(raw['font']),
        color=_as_color(raw['color']),
    )


def _parse_status_bar(raw: dict[str, Any]) -> StatusBarSpec:
    return StatusBarSpec(
        box=_as_box(raw['box']),
        background=_as_color(raw['background']),
        time=_parse_left_text(raw['time']),
    )


def _parse_drawing(raw: dict[str, Any]) -> DrawingSpec:
    return DrawingSpec(
        som_gap=int(raw['som_gap']),
        som_y_offset=int(raw['som_y_offset']),
        som_color=_as_color(raw['som_color']),
        underline_y_offset=int(raw['underline_y_offset']),
        underline_thickness=int(raw['underline_thickness']),
        underline_left_offset=int(raw['underline_left_offset']),
        underline_right_offset=int(raw['underline_right_offset']),
    )


def _parse_amount(raw: dict[str, Any], background: Color) -> AmountSpec:
    return AmountSpec(
        low_number_box=_as_box(raw['low_number_box']),
        low_qr_box=_as_box(raw['low_qr_box']),
        low_center_x=int(raw['low_center_x']),
        low_y=int(raw['low_y']),
        low_font=str(raw['low_font']),
        low_color=_as_color(raw['low_color']),
        high_box=_as_box(raw['high_box']),
        high_center_x=int(raw['high_center_x']),
        high_y=int(raw['high_y']),
        high_font=str(raw['high_font']),
        som_font=str(raw['som_font']),
        erase_color=background,
    )


def _parse_cover_boxes(raw: Any) -> tuple[CoverBoxSpec, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("cover_boxes должен быть массивом")
    return tuple(
        CoverBoxSpec(
            box=_as_box(item['box']),
            color=_as_color(item['color']),
        )
        for item in raw
    )


def _parse_number_main(raw: dict[str, Any]) -> NumberMainSpec:
    return NumberMainSpec(
        phone_box=_as_box(raw['phone_box']),
        phone_text=_parse_centered_text(raw['phone_text']),
        date_box=_as_box(raw['date_box']),
        date_text=_parse_centered_text(raw['date_text']),
        cover_boxes=_parse_cover_boxes(raw.get('cover_boxes')),
    )


def _parse_qr_main(raw: dict[str, Any]) -> QrMainSpec:
    return QrMainSpec(
        name_box=_as_box(raw['name_box']),
        name_text=_parse_centered_text(raw['name_text']),
        phone_box=_as_box(raw['phone_box']),
        phone_text=_parse_left_text(raw['phone_text']),
        date_box=_as_box(raw['date_box']),
        date_text=_parse_centered_text(raw['date_text']),
    )


def _parse_main(raw: dict[str, Any]) -> MainLayout:
    background = _as_color(raw['background'])
    return MainLayout(
        status=_parse_status_bar(raw['status']),
        background=background,
        amount=_parse_amount(raw['amount'], background),
        number=_parse_number_main(raw['number']),
        qr=_parse_qr_main(raw['qr']),
    )


def _parse_detail_fields(raw: dict[str, Any]) -> dict[str, DetailFieldSpec]:
    return {
        name: DetailFieldSpec(
            box=_as_box(field['box']),
            y=int(field['y']),
            rx=int(field['rx']),
            font=str(field['font']),
            color=_as_color(field['color']),
        )
        for name, field in raw.items()
    }


def _parse_details_layout(raw: dict[str, Any]) -> DetailsLayout:
    return DetailsLayout(
        status=_parse_status_bar(raw['status']),
        background=_as_color(raw['background']),
        fields=_parse_detail_fields(raw['fields']),
    )


def _parse_details(raw: dict[str, Any]) -> DetailsSections:
    return DetailsSections(
        number=_parse_details_layout(raw['number']),
        qr=_parse_details_layout(raw['qr']),
    )


def _referenced_fonts(profile: LayoutProfile) -> set[str]:
    names = {
        profile.main.status.time.font,
        profile.main.amount.low_font,
        profile.main.amount.high_font,
        profile.main.amount.som_font,
        profile.main.number.phone_text.font,
        profile.main.number.date_text.font,
        profile.main.qr.name_text.font,
        profile.main.qr.phone_text.font,
        profile.main.qr.date_text.font,
        profile.details.number.status.time.font,
        profile.details.qr.status.time.font,
    }
    for layout in (profile.details.number, profile.details.qr):
        names.update(field.font for field in layout.fields.values())
    return names


def _validate_profile(profile: LayoutProfile) -> None:
    if profile.reference_width <= 0 or profile.reference_height <= 0:
        raise LayoutProfileError(
            "reference_width и reference_height должны быть больше нуля"
        )
    if not profile.fonts:
        raise LayoutProfileError("В профиле не описаны шрифты")
    missing_fonts = sorted(_referenced_fonts(profile) - set(profile.fonts))
    if missing_fonts:
        raise LayoutProfileError(
            "В профиле не описаны шрифты: " + ", ".join(missing_fonts)
        )
    for label, layout in (
        ('details.number', profile.details.number),
        ('details.qr', profile.details.qr),
    ):
        missing_fields = sorted(DETAIL_FIELDS - set(layout.fields))
        if missing_fields:
            raise LayoutProfileError(
                f"В {label} не хватает полей: " + ", ".join(missing_fields)
            )
    if profile.nav_bar.x_step <= 0:
        raise LayoutProfileError("nav_bar.x_step должен быть больше нуля")
    if profile.nav_bar.height < 0:
        raise LayoutProfileError("nav_bar.height не может быть отрицательным")


@lru_cache(maxsize=None)
def load_layout_profile(profile_name: str, layout_dir: str) -> LayoutProfile:
    path = layout_profile_path(profile_name, layout_dir)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError as exc:
        raise LayoutProfileError(f"Профиль разметки не найден: {path}") from exc
    except json.JSONDecodeError as exc:
        raise LayoutProfileError(f"Ошибка JSON в профиле {path}: {exc}") from exc

    try:
        nav_raw = data['nav_bar']
        profile = LayoutProfile(
            name=str(data.get('name', profile_name)),
            reference_width=int(data['reference_width']),
            reference_height=int(data['reference_height']),
            nav_bar=NavBarSpec(
                height=int(nav_raw['height']),
                x_margin=int(nav_raw['x_margin']),
                x_step=int(nav_raw['x_step']),
                bright_threshold=int(nav_raw['bright_threshold']),
                bright_pixels=int(nav_raw['bright_pixels']),
                fill=_as_color(nav_raw['fill']),
            ),
            drawing=_parse_drawing(data['drawing']),
            fonts=_parse_fonts(data['fonts']),
            main=_parse_main(data['main']),
            details=_parse_details(data['details']),
        )
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise LayoutProfileError(f"Некорректный профиль разметки {path}: {exc}") from exc

    _validate_profile(profile)
    return profile


def get_layout_profile() -> LayoutProfile:
    return load_layout_profile(LAYOUT_PROFILE, LAYOUT_DIR)
