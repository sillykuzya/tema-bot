import os
import shutil
import unittest
from pathlib import Path

os.environ.setdefault('BOT_TOKEN', 'test-token')

import pytesseract  # noqa: E402

from botapp.ocr import OCRService  # noqa: E402


def _can_run_russian_ocr() -> bool:
    if not shutil.which('tesseract'):
        return False
    try:
        return 'rus' in pytesseract.get_languages(config='')
    except Exception:
        return False


class OCRHelpersTest(unittest.TestCase):
    def test_extract_kg_phone_validates_prefix(self) -> None:
        self.assertEqual(
            OCRService._extract_kg_phone('996555123456'),
            '996555123456',
        )
        # Первый кандидат с неверным префиксом пропускается.
        self.assertEqual(
            OCRService._extract_kg_phone('996100123456996700123456'),
            '996700123456',
        )
        self.assertIsNone(OCRService._extract_kg_phone('123456789012'))
        self.assertIsNone(OCRService._extract_kg_phone(''))

    def test_plausible_name_filters_ui_words(self) -> None:
        self.assertTrue(OCRService._is_plausible_name('Акмаль Н.'))
        self.assertFalse(OCRService._is_plausible_name('Чек'))
        self.assertFalse(OCRService._is_plausible_name('Скачать'))


@unittest.skipUnless(
    _can_run_russian_ocr(),
    "Нужен tesseract с русским языком",
)
class OCRRealScreenshotsTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parent.parent

    def _recognize(self, relative_path: str):
        path = self.ROOT / relative_path
        if not path.exists():
            self.skipTest(f"Нет файла {path}")
        service = OCRService()
        return service.recognize_recipient(path.read_bytes())

    def test_number_details_screenshot(self) -> None:
        result = self._recognize('screenshots/number_details.jpg')
        self.assertEqual(result.phone, '996500073701')
        self.assertEqual(result.name, 'Акмаль Н.')
        self.assertTrue(result.complete)
        self.assertGreater(result.confidence, 0.0)
        self.assertLessEqual(result.confidence, 1.0)

    def test_qr_details_screenshot(self) -> None:
        result = self._recognize('screenshots/qr_details.jpg')
        self.assertEqual(result.phone, '996709423674')
        self.assertEqual(result.name, 'Исхак А.')
        self.assertTrue(result.complete)


if __name__ == '__main__':
    unittest.main()
