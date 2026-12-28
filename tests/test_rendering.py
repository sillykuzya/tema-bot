import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

os.environ.setdefault('BOT_TOKEN', 'test-token')

from botapp.config import (  # noqa: E402
    INPUT_NUMBER,
    INPUT_NUMBER_DETAILS,
    INPUT_QR,
    INPUT_QR_DETAILS,
    check_files,
)
from botapp.layout import get_layout_profile, scale_box  # noqa: E402
from botapp.receipts import (  # noqa: E402
    make_number,
    make_number_details,
    make_qr,
    make_qr_details,
)

BG = np.array([29, 30, 34])

QR_DETAILS_ZONES = {
    'date': (500, 505, 890, 565),
    'name': (560, 645, 890, 710),
    'phone': (560, 800, 890, 865),
    'amount': (500, 985, 890, 1050),
    'ticket': (500, 1145, 890, 1215),
    # КГС-суффикс в шаблоне остаётся, поэтому проверяем только цифры.
    'account': (440, 1070, 784, 1135),
}

NUMBER_DETAILS_ZONES = {
    'date': (500, 505, 890, 565),
    'phone': (560, 720, 890, 790),
    'name': (560, 800, 890, 865),
    'amount': (500, 875, 890, 940),
    'ticket': (500, 955, 890, 1025),
    'account': (440, 1030, 784, 1095),
}

QR_MAIN_ZONES = {
    'name': (200, 700, 700, 770),
    # Статичный текст «Платеж по QR» заканчивается левее x=445.
    'phone': (445, 765, 800, 825),
    'date': (250, 825, 700, 880),
}

NUMBER_MAIN_ZONES = {
    'phone': (150, 700, 800, 785),
    'date': (150, 775, 800, 840),
}


@unittest.skipIf(bool(check_files()), "Нет шрифтов/шаблонов для рендера")
class RenderingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.profile = get_layout_profile()
        with Image.open(INPUT_QR) as template:
            cls.scale = cls.profile.scale_for(template.width)
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmpdir.name)
        with patch(
            'botapp.receipts._current_time_strings',
            return_value=('09:41', '01.02.2030 09:41:00'),
        ), patch(
            'botapp.receipts.random_ticket',
            return_value='1234567890',
        ), patch(
            'botapp.receipts.random_account',
            return_value='1111222233334444',
        ):
            renders = {
                'qr_details': make_qr_details(
                    '500', '996509509372', 'Тестовый Т.'
                ),
                'number_details': make_number_details(
                    '500', '996500073701', 'Тестовый Т.'
                ),
                'qr_main': make_qr('500', '996509509372', 'Тестовый Т.'),
                'number_main': make_number('500', '996500073701'),
                'qr_small': make_qr('50', '996509509372', 'Тестовый Т.'),
                'number_small': make_number('50', '996500073701'),
                'qr_high': make_qr('150', '996509509372', 'Тестовый Т.'),
                'number_high': make_number('520', '996500073701'),
                'qr_decimal': make_qr('99.99', '996509509372', 'Тестовый Т.'),
                'number_decimal': make_number('99.99', '996500073701'),
            }
        cls.paths = {}
        for name, blob in renders.items():
            path = cls.out / f'{name}.jpg'
            path.write_bytes(blob.getvalue())
            cls.paths[name] = str(path)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmpdir.cleanup()

    @staticmethod
    def _arr(path: str) -> np.ndarray:
        with Image.open(path) as img:
            return np.array(img.convert('RGB')).astype(int)

    def _assert_boxes_cover_old_text(
        self,
        template_path: str,
        boxes: dict[str, tuple[int, int, int, int]],
        zones: dict[str, tuple[int, int, int, int]],
    ) -> None:
        arr = self._arr(template_path)
        for field, zone in zones.items():
            x1, y1, x2, y2 = zone
            sub = arr[y1:y2, x1:x2]
            mask = np.abs(sub - BG).sum(axis=2) > 60
            ys, xs = np.where(mask)
            self.assertGreater(
                len(xs), 0, f"В шаблоне {template_path} не найдено старое поле {field}"
            )
            abs_x = xs + x1
            abs_y = ys + y1
            box = scale_box(boxes[field], self.scale)
            outside = (
                (abs_x < box[0])
                | (abs_x > box[2])
                | (abs_y < box[1])
                | (abs_y > box[3])
            )
            self.assertEqual(
                int(outside.sum()),
                0,
                f"Старый текст поля {field} выходит за область стирания {box}",
            )

    def _band(
        self,
        path: str,
        zone: tuple[int, int, int, int],
    ) -> tuple[int, int, int, int]:
        x1, y1, x2, y2 = zone
        arr = self._arr(path)
        mask = np.abs(arr[y1:y2, x1:x2] - BG).sum(axis=2) > 60
        ys, xs = np.where(mask)
        self.assertGreater(len(xs), 0, f"Пустая область {zone} на {path}")
        return (
            int(xs.min() + x1),
            int(ys.min() + y1),
            int(xs.max() + x1),
            int(ys.max() + y1),
        )

    def _assert_rows_aligned(
        self,
        template_path: str,
        rendered_path: str,
        zones: dict[str, tuple[int, int, int, int]],
    ) -> None:
        for field, zone in zones.items():
            old = self._band(template_path, zone)
            new = self._band(rendered_path, zone)
            old_center = (old[1] + old[3]) / 2
            new_center = (new[1] + new[3]) / 2
            self.assertLessEqual(
                abs(old_center - new_center),
                2.5,
                f"{field} съехало по вертикали: шаблон {old}, рендер {new}",
            )

    def test_details_erase_boxes_cover_template_values(self) -> None:
        self._assert_boxes_cover_old_text(
            INPUT_QR_DETAILS,
            {k: v.box for k, v in self.profile.details.qr.fields.items()},
            QR_DETAILS_ZONES,
        )
        self._assert_boxes_cover_old_text(
            INPUT_NUMBER_DETAILS,
            {k: v.box for k, v in self.profile.details.number.fields.items()},
            NUMBER_DETAILS_ZONES,
        )

    def _assert_box_covers_zone(
        self,
        template_path: str,
        box: tuple[int, int, int, int],
        zone: tuple[int, int, int, int],
        message: str,
    ) -> None:
        x1, y1, x2, y2 = zone
        arr = self._arr(template_path)
        sub = arr[y1:y2, x1:x2]
        mask = np.abs(sub - BG).sum(axis=2) > 20
        ys, xs = np.where(mask)
        self.assertGreater(len(xs), 0, f"В шаблоне не найдено поле: {message}")
        abs_x = xs + x1
        abs_y = ys + y1
        scaled = scale_box(box, self.scale)
        outside = (
            (abs_x < scaled[0])
            | (abs_x > scaled[2])
            | (abs_y < scaled[1])
            | (abs_y > scaled[3])
        )
        self.assertEqual(
            int(outside.sum()),
            0,
            f"{message}: старые пиксели вне области стирания {scaled}",
        )

    def _assert_background(
        self,
        path: str,
        zone: tuple[int, int, int, int],
    ) -> None:
        x1, y1, x2, y2 = zone
        arr = self._arr(path)
        diff = np.abs(arr[y1:y2, x1:x2] - BG).sum(axis=2)
        self.assertLessEqual(
            int(diff.max()),
            25,
            f"В области {zone} остался старый текст или лишние пиксели",
        )

    def test_amount_erase_boxes_cover_template_values(self) -> None:
        amount = self.profile.main.amount
        # При отрисовке суммы со своей «с» стирается вся старая сумма целиком,
        # включая статичный символ и подчёркивание.
        for template_path, label in (
            (INPUT_QR, 'QR'),
            (INPUT_NUMBER, 'NUMBER'),
        ):
            self._assert_box_covers_zone(
                template_path,
                amount.high_box,
                (340, 480, 570, 575),
                f'сумма и «с» {label}',
            )

    def _amount_gap(self, path: str) -> int:
        """Пустое расстояние между последней цифрой суммы и символом «с»."""
        arr = self._arr(path)
        sub = arr[490:560, 330:620]
        mask = np.abs(sub - BG).sum(axis=2) > 150
        cols = np.where(mask.any(axis=0))[0] + 330
        self.assertGreater(len(cols), 0, f"Не найдена сумма на {path}")
        bands: list[tuple[int, int]] = []
        start = prev = int(cols[0])
        for col in cols[1:]:
            x = int(col)
            if x > prev + 1:
                bands.append((start, prev))
                start = x
            prev = x
        bands.append((start, prev))
        self.assertGreaterEqual(len(bands), 2, f"Не найден символ «с» на {path}")
        return bands[-1][0] - bands[-2][1] - 1

    def test_som_spacing_matches_template(self) -> None:
        expected = {
            'qr': self._amount_gap(INPUT_QR),
            'number': self._amount_gap(INPUT_NUMBER),
        }
        rendered = {
            'qr': ('qr_main', 'qr_small', 'qr_high', 'qr_decimal'),
            'number': (
                'number_main',
                'number_small',
                'number_high',
                'number_decimal',
            ),
        }
        for mode, names in rendered.items():
            for name in names:
                self.assertLessEqual(
                    abs(self._amount_gap(self.paths[name]) - expected[mode]),
                    2,
                    f"Расстояние до «с» на {name} отличается от шаблона: "
                    f"{self._amount_gap(self.paths[name])} vs {expected[mode]}",
                )

    def test_small_and_high_amounts_have_no_template_ghosts(self) -> None:
        # Слева от новой суммы не должно оставаться фрагментов старых цифр.
        self._assert_background(self.paths['qr_small'], (350, 490, 388, 575))
        self._assert_background(self.paths['number_small'], (350, 490, 388, 575))
        # Для сумм выше порога старая сумма стирается полностью.
        self._assert_background(self.paths['qr_high'], (350, 490, 374, 575))
        self._assert_background(self.paths['number_high'], (350, 490, 370, 575))

    def test_long_decimal_amount_does_not_overlap_som(self) -> None:
        for name in ('qr_decimal', 'number_decimal'):
            self._assert_background(self.paths[name], (522, 490, 536, 580))

    def test_main_erase_boxes_cover_template_values(self) -> None:
        self._assert_boxes_cover_old_text(
            INPUT_QR,
            {
                'name': self.profile.main.qr.name_box,
                'phone': self.profile.main.qr.phone_box,
                'date': self.profile.main.qr.date_box,
            },
            QR_MAIN_ZONES,
        )
        self._assert_boxes_cover_old_text(
            INPUT_NUMBER,
            {
                'phone': self.profile.main.number.phone_box,
                'date': self.profile.main.number.date_box,
            },
            NUMBER_MAIN_ZONES,
        )

    def test_all_receipts_align_with_templates(self) -> None:
        self._assert_rows_aligned(
            INPUT_QR_DETAILS, self.paths['qr_details'], QR_DETAILS_ZONES
        )
        self._assert_rows_aligned(
            INPUT_NUMBER_DETAILS,
            self.paths['number_details'],
            NUMBER_DETAILS_ZONES,
        )
        self._assert_rows_aligned(INPUT_QR, self.paths['qr_main'], QR_MAIN_ZONES)
        self._assert_rows_aligned(
            INPUT_NUMBER, self.paths['number_main'], NUMBER_MAIN_ZONES
        )

    def test_number_main_ad_is_completely_covered(self) -> None:
        for cover in self.profile.main.number.cover_boxes:
            x1, y1, x2, y2 = scale_box(cover.box, self.scale)
            arr = self._arr(self.paths['number_main'])
            sub = arr[y1 + 1:y2, x1 + 1:x2]
            expected = np.array(cover.color)
            self.assertTrue(
                np.all(sub == expected),
                "В области закрытия рекламы остались пиксели баннера",
            )

    def test_details_account_preserves_static_kgs(self) -> None:
        # Суффикс KGS в шаблоне не стирается и остаётся на месте.
        for tpl, rendered, zone in (
            (
                INPUT_QR_DETAILS,
                self.paths['qr_details'],
                (784, 1085, 860, 1130),
            ),
            (
                INPUT_NUMBER_DETAILS,
                self.paths['number_details'],
                (784, 1045, 860, 1090),
            ),
        ):
            old = self._arr(tpl)
            new = self._arr(rendered)
            x1, y1, x2, y2 = zone
            # Сравниваем не только наличие, но и совпадение пикселей KGS.
            self.assertLess(
                np.abs(old[y1:y2, x1:x2] - new[y1:y2, x1:x2]).mean(),
                12.0,
                "Статичный суффикс KGS изменился",
            )


if __name__ == '__main__':
    unittest.main()
