"""OCR: распознавание номера и имени со скриншота."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import ClassVar, Optional

import numpy as np
import pytesseract
from PIL import Image, ImageFilter, ImageOps

from .formatting import parse_name_from_ocr, validate_phone
from .logging_setup import logger


@dataclass(frozen=True)
class OCRResult:
    """Результат распознавания реквизитов получателя."""

    phone: Optional[str] = None
    name: Optional[str] = None
    confidence: float = 0.0
    variant: str = ""

    @property
    def complete(self) -> bool:
        return bool(self.phone and self.name)

    @property
    def confidence_percent(self) -> int:
        return max(0, min(100, int(round(self.confidence * 100))))


class OCRService:
    """Сервис распознавания реквизитов получателя на изображении."""

    PSM_MODES: ClassVar[tuple[int, ...]] = (6, 11, 4)
    MIN_PHONE_NAME_CONFIDENCE: ClassVar[float] = 0.4
    NAME_STOPWORDS: ClassVar[frozenset[str]] = frozenset(
        {'чек', 'скачать', 'детали', 'операции', 'получатель', 'итого'}
    )

    def recognize_recipient(self, image_bytes: bytes) -> OCRResult:
        """Распознаёт номер и имя, перебирая варианты предобработки."""
        try:
            img = self._load_gray(image_bytes)
            best_phone: Optional[str] = None
            best_phone_conf = 0.0
            best_name: Optional[str] = None
            best_name_conf = 0.0
            best_variant = ""

            for variant_name, variant_img in self._preprocess_variants(img):
                if best_phone is None:
                    phone, phone_conf = self._recognize_phone(variant_img)
                    if phone:
                        best_phone = phone
                        best_phone_conf = phone_conf
                        best_variant = best_variant or variant_name
                        logger.debug(
                            "OCR: номер распознан вариантом %s (%.0f%%)",
                            variant_name,
                            phone_conf * 100,
                        )
                if best_name is None:
                    name, name_conf = self._recognize_name(variant_img)
                    if name:
                        best_name = name
                        best_name_conf = name_conf
                        best_variant = best_variant or variant_name
                        logger.debug(
                            "OCR: имя распознано вариантом %s (%.0f%%)",
                            variant_name,
                            name_conf * 100,
                        )
                if best_phone and best_name:
                    break

            if best_phone and best_name:
                confidence = (best_phone_conf + best_name_conf) / 2
            elif best_phone:
                confidence = best_phone_conf * 0.5
            elif best_name:
                confidence = best_name_conf * 0.5
            else:
                confidence = 0.0

            return OCRResult(
                phone=best_phone,
                name=best_name,
                confidence=round(confidence, 2),
                variant=best_variant,
            )
        except Exception:
            logger.exception("OCR error")
            return OCRResult()

    def parse_phone_name_from_image(
        self,
        image_bytes: bytes,
    ) -> tuple[Optional[str], Optional[str]]:
        """Совместимый интерфейс: возвращает только номер и имя."""
        result = self.recognize_recipient(image_bytes)
        return result.phone, result.name

    @staticmethod
    def _load_gray(image_bytes: bytes) -> Image.Image:
        img = Image.open(io.BytesIO(image_bytes)).convert('L')
        w, h = img.size
        if h < 400:
            scale = 400 / h
            img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        return img

    @staticmethod
    def _binarize(img: Image.Image) -> Image.Image:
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
        return Image.fromarray(arr)

    def _preprocess_variants(
        self,
        img: Image.Image,
    ) -> list[tuple[str, Image.Image]]:
        gray = img.filter(ImageFilter.MedianFilter(size=3))
        variants: list[tuple[str, Image.Image]] = [
            ('otsu', self._binarize(gray)),
        ]

        contrast = ImageOps.invert(ImageOps.autocontrast(img, cutoff=1))
        contrast = contrast.filter(
            ImageFilter.UnsharpMask(radius=1, percent=150, threshold=3)
        )
        variants.append(('contrast', contrast))

        w, h = img.size
        if h < 1400:
            up = img.resize((int(w * 1.6), int(h * 1.6)), Image.LANCZOS)
        else:
            up = img
        up = up.filter(ImageFilter.MedianFilter(size=3))
        variants.append(('otsu_scaled', self._binarize(up)))

        equalized = ImageOps.equalize(gray)
        variants.append(('equalized', self._binarize(equalized)))
        return variants

    @staticmethod
    def _ocr_lines(img: Image.Image, config: str) -> list[tuple[str, float]]:
        try:
            data = pytesseract.image_to_data(
                img,
                config=config,
                output_type=pytesseract.Output.DICT,
            )
        except Exception:
            logger.debug(
                "image_to_data не сработал, используем image_to_string",
                exc_info=True,
            )
            text = pytesseract.image_to_string(img, config=config)
            return [(line.strip(), 0.5) for line in text.splitlines() if line.strip()]

        groups: dict[tuple[int, int, int], list[tuple[str, float]]] = {}
        words = data.get('text', [])
        for index in range(len(words)):
            word = str(words[index]).strip()
            if not word:
                continue
            key = (
                int(data['block_num'][index]),
                int(data['par_num'][index]),
                int(data['line_num'][index]),
            )
            try:
                conf = float(data['conf'][index])
            except (TypeError, ValueError):
                conf = -1.0
            groups.setdefault(key, []).append((word, conf))

        lines: list[tuple[str, float]] = []
        for key in sorted(groups):
            parts = groups[key]
            text = ' '.join(word for word, _ in parts).strip()
            confs = [conf for _, conf in parts if conf >= 0]
            line_conf = (sum(confs) / len(confs) / 100.0) if confs else 0.0
            if line_conf <= 0:
                # Tesseract иногда отдаёт conf=0 для строк с whitelist —
                # считаем такую уверенность неизвестной, а не нулевой.
                line_conf = 0.5
            if text:
                lines.append((text, min(1.0, line_conf)))
        return lines

    @staticmethod
    def _extract_kg_phone(digits_str: str) -> Optional[str]:
        start = 0
        while True:
            idx = digits_str.find('996', start)
            if idx == -1:
                return None
            candidate = digits_str[idx:idx + 12]
            if len(candidate) == 12 and validate_phone(candidate):
                return candidate
            start = idx + 1

    def _recognize_phone(self, img: Image.Image) -> tuple[Optional[str], float]:
        best_phone: Optional[str] = None
        best_conf = 0.0
        for psm in self.PSM_MODES:
            config = f'--psm {psm} -c tessedit_char_whitelist=0123456789+()- '
            lines = self._ocr_lines(img, config)
            logger.debug("OCR digits (psm=%s): %r", psm, lines)
            for line, conf in lines:
                digits = re.sub(r'\D', '', line)
                candidate = self._extract_kg_phone(digits)
                if candidate and (best_phone is None or conf > best_conf):
                    best_phone = candidate
                    best_conf = conf
            if best_phone:
                break
        return best_phone, max(0.0, min(1.0, best_conf))

    @classmethod
    def _is_plausible_name(cls, name: str) -> bool:
        first = name.split()[0].strip('.').lower() if name.split() else ''
        return bool(first) and first not in cls.NAME_STOPWORDS

    def _recognize_name(self, img: Image.Image) -> tuple[Optional[str], float]:
        best_name: Optional[str] = None
        best_conf = 0.0
        for psm in self.PSM_MODES:
            config = (f'--psm {psm} -l rus -c '
                      f'tessedit_char_whitelist=АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
                      f'абвгдеёжзийклмнопрстуфхцчшщъыьэюя ')
            lines = self._ocr_lines(img, config)
            logger.debug("OCR name (psm=%s): %r", psm, lines)
            text = '\n'.join(line for line, _ in lines)
            name = parse_name_from_ocr(text)
            if name and self._is_plausible_name(name):
                matching = [
                    conf
                    for line, conf in lines
                    if parse_name_from_ocr(line) == name
                ]
                if matching:
                    conf = max(matching)
                elif lines:
                    conf = sum(line_conf for _, line_conf in lines) / len(lines)
                else:
                    conf = 0.0
                if best_name is None or conf > best_conf:
                    best_name = name
                    best_conf = conf
            if best_name and best_conf >= self.MIN_PHONE_NAME_CONFIDENCE:
                break
        return best_name, max(0.0, min(1.0, best_conf))
