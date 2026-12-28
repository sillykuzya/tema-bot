import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('BOT_TOKEN', 'test-token')

from botapp.config import check_files  # noqa: E402
from botapp.offline import main as offline_main, run_console  # noqa: E402
from botapp.ocr import OCRResult  # noqa: E402


class _FakeOCR:
    def __init__(self, result: OCRResult) -> None:
        self.result = result

    def recognize_recipient(self, image_bytes: bytes) -> OCRResult:
        return self.result


@unittest.skipIf(bool(check_files()), "Нет шрифтов/шаблонов для рендера")
class OfflineConsoleTest(unittest.TestCase):
    ROOT = Path(__file__).resolve().parent.parent

    def _run_main(self, inputs, tmpdir):
        out = io.StringIO()
        with patch('builtins.input', side_effect=inputs), redirect_stdout(out):
            code = offline_main(['--out', tmpdir])
        return code, out.getvalue()

    def test_manual_qr_generation_and_exit(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            code, output = self._run_main(
                [
                    '2',                # QR
                    '1',                # вручную
                    '0555 123 456',     # номер
                    'тестовый т',       # имя
                    '500',              # сумма
                    'д',                # создать
                    '0',                # выход
                ],
                tmpdir,
            )
            self.assertEqual(code, 0)
            self.assertIn('Готово', output)
            self.assertIn('996555123456', output)
            self.assertIn('Тестовый Т.', output)
            files = sorted(Path(tmpdir).glob('qr_*_*.jpg'))
            self.assertEqual(len(files), 2)
            self.assertTrue(any('_main' in f.name for f in files))
            self.assertTrue(any('_details' in f.name for f in files))

    def test_invalid_input_retries_and_decline_creates_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            code, output = self._run_main(
                [
                    '1',                # номер
                    '1',                # вручную
                    '123',              # неверный номер
                    '0555 123 456',
                    '123',              # неверное имя
                    'Тестовый Т.',
                    'abc',              # неверная сумма
                    '500',
                    'н',                # не создавать
                    '0',
                ],
                tmpdir,
            )
            self.assertEqual(code, 0)
            self.assertIn('неверный номер', output)
            self.assertIn('Отменено', output)
            self.assertEqual(list(Path(tmpdir).glob('*.jpg')), [])

    def test_zero_returns_to_menu_and_exits(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            code, output = self._run_main(['1', '1', '0', '0'], tmpdir)
            self.assertEqual(code, 0)
            self.assertIn('Возврат в меню', output)
            self.assertIn('До выхода', output)

    def test_ocr_branch_prefills_phone_and_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            image = Path(tmpdir) / 'photo.jpg'
            image.write_bytes(b'fake-image')
            fake = _FakeOCR(
                OCRResult(
                    phone='996509509372',
                    name='Ноздреватых А.',
                    confidence=0.88,
                )
            )
            out = io.StringIO()
            inputs = [
                '2',        # QR
                '2',        # OCR
                str(image),
                'д',        # использовать распознанное
                '500',      # сумма
                'д',        # создать
                '0',        # выход
            ]
            with patch('builtins.input', side_effect=inputs), redirect_stdout(out):
                code = run_console(Path(tmpdir), ocr_service=fake)
            self.assertEqual(code, 0)
            text = out.getvalue()
            self.assertIn('уверенность 88%', text)
            self.assertIn('Ноздреватых А.', text)
            self.assertEqual(len(list(Path(tmpdir).glob('qr_*_main.jpg'))), 1)

    def test_offline_module_imports_without_bot_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env = os.environ.copy()
            env.pop('BOT_TOKEN', None)
            env['BOT_BASE_DIR'] = tmpdir
            env['PYTHONPATH'] = os.pathsep.join(
                part for part in (str(self.ROOT), env.get('PYTHONPATH', '')) if part
            )
            result = subprocess.run(
                [
                    sys.executable,
                    '-c',
                    'import botapp.offline; print("ok")',
                ],
                cwd=str(self.ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
