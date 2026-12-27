import unittest

from botapp.formatting import (
    ValidationError,
    format_amount,
    normalize_name,
    normalize_phone,
    parse_amount,
    validate_amount,
    validate_phone,
)


class FormattingTest(unittest.TestCase):
    def test_normalize_name(self) -> None:
        self.assertEqual(normalize_name('александр м'), 'Александр М.')
        self.assertEqual(normalize_name('  иван '), 'Иван')
        self.assertEqual(normalize_name(''), '')

    def test_validate_phone(self) -> None:
        self.assertTrue(validate_phone('996555123456'))
        self.assertFalse(validate_phone('996100123456'))
        self.assertFalse(validate_phone('99655512345'))

    def test_normalize_phone(self) -> None:
        self.assertEqual(normalize_phone('0555 123 456'), '996555123456')
        self.assertEqual(normalize_phone('+996 700 123 456'), '996700123456')
        self.assertIsNone(normalize_phone('123'))
        self.assertIsNone(normalize_phone(''))

    def test_validate_amount(self) -> None:
        self.assertEqual(validate_amount('1 000,50'), '1 000,50')
        self.assertEqual(parse_amount('1 000,50'), 1000.5)
        for bad in ('.', '1..2', '1.2.3', '0', '-5', ''):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    validate_amount(bad)

    def test_format_amount(self) -> None:
        self.assertEqual(format_amount('1500'), '1 500')
        self.assertEqual(format_amount('500'), '500')


if __name__ == '__main__':
    unittest.main()
