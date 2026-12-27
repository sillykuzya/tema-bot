import unittest

from botapp.formatting import ValidationError
from botapp.state import Mode, Step, UserState, delete_state, get_state, set_state


class UserStateTest(unittest.TestCase):
    def test_set_fields_validate_values(self) -> None:
        state = UserState(msg_id=1)
        state.set_mode('qr')
        state.set_phone('0555 123 456')
        state.set_name('иван п')
        state.set_amount('1500')

        self.assertEqual(state.mode, Mode.QR)
        self.assertEqual(state.phone, '996555123456')
        self.assertEqual(state.name, 'Иван П.')
        self.assertEqual(state.step, Step.CHOOSE)
        self.assertEqual(
            state.get_generation_data(),
            (Mode.QR, '1500', '996555123456', 'Иван П.'),
        )

    def test_invalid_values_raise(self) -> None:
        state = UserState(msg_id=1)
        with self.assertRaises(ValidationError):
            state.set_phone('123')
        with self.assertRaises(ValidationError):
            state.set_name('123')
        with self.assertRaises(ValidationError):
            state.set_amount('1..2')
        with self.assertRaises(ValidationError):
            state.set_mode('unknown')

    def test_generation_data_requires_all_fields(self) -> None:
        state = UserState(msg_id=1)
        with self.assertRaises(ValidationError):
            state.get_generation_data()

    def test_state_store(self) -> None:
        state = UserState(msg_id=10)
        set_state(5, state)
        self.assertIs(get_state(5), state)
        delete_state(5)
        self.assertIsNone(get_state(5))


if __name__ == '__main__':
    unittest.main()
