"""Примитивы работы с изображениями."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from .config import Box, Color
from .layout import (
    DrawingSpec,
    LayoutProfile,
    StatusBarSpec,
    scale_box,
    scale_int,
)


def erase(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    c: Color,
) -> None:
    draw.rectangle([x1, y1, x2, y2], fill=c)


def rtext(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    rx: int,
    font: ImageFont.FreeTypeFont,
    color: Color,
) -> None:
    w = font.getbbox(text)[2] - font.getbbox(text)[0]
    draw.text((rx - w, y), text, fill=color, font=font)


def ctext(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    cx: int,
    font: ImageFont.FreeTypeFont,
    color: Color,
) -> None:
    w = font.getbbox(text)[2] - font.getbbox(text)[0]
    draw.text((cx - w // 2, y), text, fill=color, font=font)


def has_nav_bar(img: Image.Image, profile: LayoutProfile, scale: float) -> bool:
    w, h = img.size
    nav = profile.nav_bar
    nav_height = scale_int(nav.height, scale)
    x_margin = scale_int(nav.x_margin, scale)
    x_step = max(1, scale_int(nav.x_step, scale))
    bright = 0
    for y in range(h - nav_height, h):
        for x in range(x_margin, w - x_margin, x_step):
            r, g, b = img.getpixel((x, y))
            if (
                r > nav.bright_threshold
                or g > nav.bright_threshold
                or b > nav.bright_threshold
            ):
                bright += 1
                if bright > nav.bright_pixels:
                    return True
    return False


def draw_som_with_underline(
    draw: ImageDraw.ImageDraw,
    amount_display: str,
    cx: int,
    y_base: int,
    f_amount: ImageFont.FreeTypeFont,
    f_som: ImageFont.FreeTypeFont,
    drawing: DrawingSpec,
    scale: float,
    amount_color: Color,
) -> None:
    """Рисует сумму с символом 'с' и подчёркиванием."""
    w_amount = f_amount.getbbox(amount_display)[2] - f_amount.getbbox(amount_display)[0]
    w_som = f_som.getbbox("с")[2] - f_som.getbbox("с")[0]
    gap = scale_int(drawing.som_gap, scale)
    total_w = w_amount + gap + w_som
    x_start = cx - total_w // 2

    draw.text((x_start, y_base), amount_display, fill=amount_color, font=f_amount)

    som_x = x_start + w_amount + gap
    som_y = y_base + scale_int(drawing.som_y_offset, scale)
    draw.text((som_x, som_y), "с", fill=drawing.som_color, font=f_som)
    bb = f_som.getbbox("с")
    underline_y = som_y + bb[3] + scale_int(drawing.underline_y_offset, scale)
    draw.rectangle(
        [
            som_x + scale_int(drawing.underline_left_offset, scale),
            underline_y,
            som_x + w_som + scale_int(drawing.underline_right_offset, scale),
            underline_y + scale_int(drawing.underline_thickness, scale),
        ],
        fill=drawing.som_color,
    )


def load_template(path: str, profile: LayoutProfile) -> Image.Image:
    with Image.open(path) as source:
        img = source.convert("RGB")
    scale = profile.scale_for(img.width)
    if has_nav_bar(img, profile, scale):
        draw = ImageDraw.Draw(img)
        w, h = img.size
        nav_height = scale_int(profile.nav_bar.height, scale)
        erase(draw, 0, h - nav_height, w, h, profile.nav_bar.fill)
    return img


def save_image(img: Image.Image) -> io.BytesIO:
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=97)
    buf.seek(0)
    return buf


def draw_status_bar(
    draw: ImageDraw.ImageDraw,
    time_str: str,
    status: StatusBarSpec,
    profile: LayoutProfile,
    scale: float,
) -> None:
    box: Box = scale_box(status.box, scale)
    erase(draw, *box, status.background)
    time_spec = status.time
    draw.text(
        (
            scale_int(time_spec.x, scale),
            scale_int(time_spec.y, scale),
        ),
        time_str,
        fill=time_spec.color,
        font=profile.get_font(time_spec.font, scale),
    )
