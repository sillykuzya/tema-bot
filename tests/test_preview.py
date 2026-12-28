import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('BOT_TOKEN', 'test-token')

from PIL import Image  # noqa: E402

from botapp.config import check_files  # noqa: E402
from botapp.preview import main as preview_main  # noqa: E402


@unittest.skipIf(bool(check_files()), "Нет шрифтов/шаблонов для рендера")
class PreviewCliTest(unittest.TestCase):
    def test_qr_preview_creates_both_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, patch(
            'botapp.receipts._current_time_strings',
            return_value=('09:41', '01.02.2030 09:41:00'),
        ):
            code = preview_main([
                'qr',
                '500',
                '996509509372',
                'Ноздреватых А.',
                '--out',
                tmpdir,
            ])
            self.assertEqual(code, 0)
            for suffix in ('main', 'details'):
                path = Path(tmpdir) / f'qr_{suffix}.jpg'
                self.assertTrue(path.exists(), path)
                with Image.open(path) as img:
                    self.assertEqual(img.size[0], 923)

    def test_qr_requires_name(self) -> None:
        code = preview_main(['qr', '500', '996509509372'])
        self.assertEqual(code, 2)

    def test_invalid_phone_rejected(self) -> None:
        code = preview_main(['number', '500', '123', 'Иван И.'])
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
