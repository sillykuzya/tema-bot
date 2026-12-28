"""Генерация изображений чеков."""
from __future__ import annotations

import io
import secrets
from datetime import datetime
from typing import Callable

from PIL import ImageDraw

from .config import (
    Box,
    INPUT_NUMBER,
    INPUT_NUMBER_DETAILS,
    INPUT_QR,
    INPUT_QR_DETAILS,
)
from .formatting import format_amount, parse_amount
from .image_ops import (
    ctext,
    draw_som_with_underline,
    draw_status_bar,
    erase,
    load_template,
    rtext,
    save_image,
)
from .layout import (
    CoverBoxSpec,
    DetailsLayout,
    LayoutProfile,
    get_layout_profile,
    scale_box,
    scale_int,
)

MainDetailsDrawer = Callable[
    [ImageDraw.ImageDraw, str, str, str, LayoutProfile, float],
    None,
]

DETAIL_FIELD_ORDER: tuple[str, ...] = (
    'date',
    'phone',
    'name',
    'amount',
    'ticket',
    'account',
)


def random_ticket() -> str:
    return str(secrets.randbelow(9_000_000_000) + 1_000_000_000)


def random_account() -> str:
    return str(secrets.randbelow(9_000_000_000_000_000) + 1_000_000_000_000_000)


def _current_time_strings() -> tuple[str, str]:
    now = datetime.now()
    return now.strftime("%H:%M"), now.strftime("%d.%m.%Y %H:%M:%S")


def _is_low_number_amount(value: float) -> bool:
    return value <= 100


def _is_low_qr_amount(value: float) -> bool:
    return value < 100


def _draw_number_recipient(
    draw: ImageDraw.ImageDraw,
    date_str: str,
    phone: str,
    name: str,
    profile: LayoutProfile,
    scale: float,
) -> None:
    main = profile.main
    number = main.number

    erase(draw, *scale_box(number.phone_box, scale), main.background)
    text = number.phone_text
    ctext(
        draw,
        f"MBANK на {phone}",
        scale_int(text.y, scale),
        scale_int(text.cx, scale),
        profile.get_font(text.font, scale),
        text.color,
    )

    erase(draw, *scale_box(number.date_box, scale), main.background)
    text = number.date_text
    ctext(
        draw,
        date_str,
        scale_int(text.y, scale),
        scale_int(text.cx, scale),
        profile.get_font(text.font, scale),
        text.color,
    )


def _draw_qr_recipient(
    draw: ImageDraw.ImageDraw,
    date_str: str,
    phone: str,
    name: str,
    profile: LayoutProfile,
    scale: float,
) -> None:
    main = profile.main
    qr = main.qr

    erase(draw, *scale_box(qr.name_box, scale), main.background)
    text = qr.name_text
    ctext(
        draw,
        name,
        scale_int(text.y, scale),
        scale_int(text.cx, scale),
        profile.get_font(text.font, scale),
        text.color,
    )

    erase(draw, *scale_box(qr.phone_box, scale), main.background)
    text = qr.phone_text
    draw.text(
        (scale_int(text.x, scale), scale_int(text.y, scale)),
        phone,
        fill=text.color,
        font=profile.get_font(text.font, scale),
    )

    erase(draw, *scale_box(qr.date_box, scale), main.background)
    text = qr.date_text
    ctext(
        draw,
        date_str,
        scale_int(text.y, scale),
        scale_int(text.cx, scale),
        profile.get_font(text.font, scale),
        text.color,
    )


def _make_main_receipt(
    *,
    profile: LayoutProfile,
    template_path: str,
    amount: str,
    phone: str,
    name: str,
    low_amount_erase: Box,
    low_amount_check: Callable[[float], bool],
    draw_details: MainDetailsDrawer,
    cover_boxes: tuple[CoverBoxSpec, ...] = (),
) -> io.BytesIO:
    """Общий рендер основного чека для перевода по номеру и QR."""
    time_str, date_str = _current_time_strings()

    img = load_template(template_path, profile)
    scale = profile.scale_for(img.width)
    draw = ImageDraw.Draw(img)
    for cover in cover_boxes:
        erase(draw, *scale_box(cover.box, scale), cover.color)
    main = profile.main
    draw_status_bar(draw, time_str, main.status, profile, scale)

    display_amount = format_amount(amount)
    clean_amount = parse_amount(amount)
    amount_spec = main.amount

    low = False
    if low_amount_check(clean_amount):
        low_font = profile.get_font(amount_spec.low_font, scale)
        bbox = low_font.getbbox(display_amount)
        text_w = bbox[2] - bbox[0]
        center_x = scale_int(amount_spec.low_center_x, scale)
        erase_box = scale_box(low_amount_erase, scale)
        # Если сумма не помещается до статичного «с», рисуем её целиком
        # со своим символом, иначе текст наедет на шаблонный «с».
        if center_x - text_w // 2 + text_w <= erase_box[2]:
            erase(draw, *erase_box, amount_spec.erase_color)
            ctext(
                draw,
                display_amount,
                scale_int(amount_spec.low_y, scale),
                center_x,
                low_font,
                amount_spec.low_color,
            )
            low = True

    if not low:
        erase(draw, *scale_box(amount_spec.high_box, scale), amount_spec.erase_color)
        draw_som_with_underline(
            draw,
            display_amount,
            scale_int(amount_spec.high_center_x, scale),
            scale_int(amount_spec.high_y, scale),
            profile.get_font(amount_spec.high_font, scale),
            profile.get_font(amount_spec.som_font, scale),
            profile.drawing,
            scale,
            amount_spec.low_color,
        )

    draw_details(draw, date_str, phone, name, profile, scale)
    return save_image(img)


def make_number(amount: str, phone: str) -> io.BytesIO:
    profile = get_layout_profile()
    return _make_main_receipt(
        profile=profile,
        template_path=INPUT_NUMBER,
        amount=amount,
        phone=phone,
        name="",
        low_amount_erase=profile.main.amount.low_number_box,
        low_amount_check=_is_low_number_amount,
        draw_details=_draw_number_recipient,
        cover_boxes=profile.main.number.cover_boxes,
    )


def make_qr(amount: str, phone: str, name: str) -> io.BytesIO:
    profile = get_layout_profile()
    return _make_main_receipt(
        profile=profile,
        template_path=INPUT_QR,
        amount=amount,
        phone=phone,
        name=name,
        low_amount_erase=profile.main.amount.low_qr_box,
        low_amount_check=_is_low_qr_amount,
        draw_details=_draw_qr_recipient,
    )


def _draw_detail_fields(
    draw: ImageDraw.ImageDraw,
    layout: DetailsLayout,
    values: dict[str, str],
    profile: LayoutProfile,
    scale: float,
) -> None:
    for field_name in DETAIL_FIELD_ORDER:
        field = layout.fields[field_name]
        erase(draw, *scale_box(field.box, scale), layout.background)
        rtext(
            draw,
            values[field_name],
            scale_int(field.y, scale),
            scale_int(field.rx, scale),
            profile.get_font(field.font, scale),
            field.color,
        )


def _make_details_receipt(
    template_path: str,
    layout: DetailsLayout,
    amount: str,
    phone: str,
    name: str,
    profile: LayoutProfile,
) -> io.BytesIO:
    time_str, date_str = _current_time_strings()
    clean_amount = parse_amount(amount)
    amount_kgs = f"{clean_amount:.2f} KGS"
    ticket = random_ticket()
    account = random_account()

    img = load_template(template_path, profile)
    scale = profile.scale_for(img.width)
    draw = ImageDraw.Draw(img)
    draw_status_bar(draw, time_str, layout.status, profile, scale)
    values = {
        'date': date_str,
        'phone': phone,
        'name': name,
        'amount': amount_kgs,
        'ticket': ticket,
        'account': account,
    }
    _draw_detail_fields(draw, layout, values, profile, scale)
    return save_image(img)


def make_number_details(amount: str, phone: str, name: str) -> io.BytesIO:
    profile = get_layout_profile()
    return _make_details_receipt(
        INPUT_NUMBER_DETAILS,
        profile.details.number,
        amount,
        phone,
        name,
        profile,
    )


def make_qr_details(amount: str, phone: str, name: str) -> io.BytesIO:
    profile = get_layout_profile()
    return _make_details_receipt(
        INPUT_QR_DETAILS,
        profile.details.qr,
        amount,
        phone,
        name,
        profile,
    )
