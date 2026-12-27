"""OCR: распознавание номера и имени со скриншота."""
from __future__ import annotations

import io
import re
from typing import ClassVar, Optional

from PIL import Image
import pytesseract

from .formatting import normalize_name
from .runtime import logger


class OCRService:
    """Сервис распознавания реквизитов получателя на изображении."""

    PSM_MODES: ClassVar[tuple[int, ...]] = (6, 11, 4)

    def parse_phone_name_from_image(
        self,
        image_bytes: bytes,
    ) -> tuple[Optional[str], Optional[str]]:
        from PIL import ImageFilter
        import numpy as np

        try:
            # ---- 1. Загрузка ----
            img = Image.open(io.BytesIO(image_bytes)).convert('L')

            # ---- 2. Апскейл мелкого фото ----
            w, h = img.size
            if h < 400:
                scale = 400 / h
                img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

            # ---- 3. Шумоподавление ----
            img = img.filter(ImageFilter.MedianFilter(size=3))

            # ---- 4. Otsu-бинаризация через numpy ----
            arr = np.array(img)
            hist, _ = np.histogram(arr, bins=256, range=(0, 256))
            total = arr.size
            sum_total = np.dot(np.arange(256), hist)
            sum_bg, weight_bg, max_var, threshold = 0.0, 0.0, 0.0, 128
            for t in range(256):
                weight_bg += hist[t]
                if weight_bg == 0:
                    continue
                weight_fg = total - weight_bg
                if weight_fg == 0:
                    break
                sum_bg += t * hist[t]
                mean_bg = sum_bg / weight_bg
                mean_fg = (sum_total - sum_bg) / weight_fg
                var_between = weight_bg * weight_fg * (mean_bg - mean_fg) ** 2
                if var_between > max_var:
                    max_var = var_between
                    threshold = t

            arr = np.where(arr > threshold, 255, 0).astype('uint8')
            if arr.mean() < 127:
                arr = 255 - arr
            img = Image.fromarray(arr)

            phone = self._recognize_phone(img)
            name = self._recognize_name(img)
            return phone, name

        except Exception:
            logger.exception("OCR error")
            return None, None

    @staticmethod
    def _extract_kg_phone(digits_str: str) -> Optional[str]:
        idx = digits_str.find('996')
        if idx == -1:
            return None
        candidate = digits_str[idx:idx + 12]
        return candidate if len(candidate) == 12 else None

    def _recognize_phone(self, img: Image.Image) -> Optional[str]:
        phone: Optional[str] = None
        for psm in self.PSM_MODES:
            config = f'--psm {psm} -c tessedit_char_whitelist=0123456789+()- '
            text = pytesseract.image_to_string(img, config=config)
            logger.debug("OCR digits (psm=%s): %r", psm, text)

            for line in text.splitlines():
                digits = re.sub(r'\D', '', line)
                candidate = self._extract_kg_phone(digits)
                if candidate:
                    phone = candidate
                    break
            if phone:
                break
        return phone

    def _recognize_name(self, img: Image.Image) -> Optional[str]:
        name: Optional[str] = None
        for psm in self.PSM_MODES:
            config = (f'--psm {psm} -l rus -c '
                      f'tessedit_char_whitelist=АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
                      f'абвгдеёжзийклмнопрстуфхцчшщъыьэюя ')
            text = pytesseract.image_to_string(img, config=config)
            logger.debug("OCR name (psm=%s): %r", psm, text)

            cleaned = ' '.join(text.split())
            words = cleaned.split()
            if not words:
                continue

            # Обычный случай: "Имя Ф." с пробелом
            match = re.search(r'([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]*\.?)', cleaned)
            if match:
                name = normalize_name(match.group(0))
                break

            # Слипшийся случай: "ИМЯФ" — весь капс без пробела, последняя буква — инициал
            first_word = words[0]
            if re.match(r'^[А-ЯЁ]{4,}$', first_word):
                first_name, initial = first_word[:-1], first_word[-1]
                name = normalize_name(f'{first_name} {initial}.')
                break

            # Запасной вариант: первое слово, похожее на имя
            for w in words:
                if len(w) >= 2 and w[0].isupper():
                    name = w.capitalize()
                    break
            if name:
                break
        return name
