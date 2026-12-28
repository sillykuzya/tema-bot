import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('BOT_TOKEN', 'test-token')

from botapp.layout import (  # noqa: E402
    LayoutProfileError,
    get_layout_profile,
    load_layout_profile,
    scale_box,
    scale_int,
)


class LayoutProfileTest(unittest.TestCase):
    def test_default_profile_reference_size(self) -> None:
        profile = get_layout_profile()
        self.assertEqual(profile.reference_width, 1080)
        self.assertEqual(profile.reference_height, 2340)
        self.assertEqual(profile.scale_for(1080), 1.0)
        self.assertEqual(profile.scale_for(720), 720 / 1080)

    def test_scaling_helpers(self) -> None:
        scale = 0.5
        self.assertEqual(scale_int(1080, scale), 540)
        self.assertEqual(scale_box((10, 20, 30, 40), scale), (5, 10, 15, 20))

    def test_default_coordinates_preserved(self) -> None:
        profile = get_layout_profile()
        self.assertEqual(profile.main.amount.low_number_box, (400, 560, 600, 660))
        self.assertEqual(profile.main.amount.low_qr_box, (400, 560, 590, 660))
        self.assertEqual(profile.main.amount.high_box, (400, 560, 665, 665))
        self.assertEqual(profile.main.number.phone_box, (235, 840, 843, 910))
        self.assertEqual(profile.main.number.date_box, (250, 916, 830, 968))
        self.assertEqual(
            [(c.box, c.color) for c in profile.main.number.cover_boxes],
            [((0, 1450, 1080, 1840), (22, 23, 25))],
        )
        self.assertEqual(profile.main.qr.name_box, (235, 842, 685, 900))
        self.assertEqual(profile.main.qr.phone_box, (523, 902, 875, 960))
        self.assertEqual(profile.details.qr.fields['account'].box, (455, 1265, 910, 1319))
        self.assertEqual(profile.nav_bar.height, 140)

    def test_custom_profile_from_layout_dir(self) -> None:
        data = json.loads(
            (Path(__file__).resolve().parent.parent / 'layouts' / 'default.json').read_text(
                encoding='utf-8'
            )
        )
        data['name'] = 'custom'
        data['reference_width'] = 720
        data['reference_height'] = 1560
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / 'custom.json').write_text(
                json.dumps(data), encoding='utf-8'
            )
            profile = load_layout_profile('custom', tmpdir)
            self.assertEqual(profile.name, 'custom')
            self.assertEqual(profile.reference_width, 720)
            self.assertEqual(profile.scale_for(720), 1.0)
            self.assertEqual(profile.scale_for(360), 0.5)

    def test_cover_boxes_are_optional(self) -> None:
        data = json.loads(
            (Path(__file__).resolve().parent.parent / 'layouts' / 'default.json').read_text(
                encoding='utf-8'
            )
        )
        data['main']['number'].pop('cover_boxes', None)
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / 'no_covers.json').write_text(
                json.dumps(data), encoding='utf-8'
            )
            profile = load_layout_profile('no_covers', tmpdir)
            self.assertEqual(profile.main.number.cover_boxes, ())

    def test_profile_validation_reports_missing_font(self) -> None:
        data = json.loads(
            (Path(__file__).resolve().parent.parent / 'layouts' / 'default.json').read_text(
                encoding='utf-8'
            )
        )
        del data['fonts']['freg']
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / 'broken.json').write_text(
                json.dumps(data), encoding='utf-8'
            )
            with self.assertRaises(LayoutProfileError):
                load_layout_profile('broken', tmpdir)


if __name__ == '__main__':
    unittest.main()
