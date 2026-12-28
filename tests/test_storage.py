import os
import tempfile
import unittest

os.environ.setdefault('BOT_TOKEN', 'test-token')

from botapp.storage import History  # noqa: E402


class HistoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._old_db_path = History.DB_PATH
        History.DB_PATH = os.path.join(self._tmpdir.name, 'history.db')
        History.init()

    def tearDown(self) -> None:
        History.DB_PATH = self._old_db_path
        self._tmpdir.cleanup()

    def test_crud(self) -> None:
        History.save(1, 'qr', '1500', '996555123456', 'Иван П.')
        rows = History.get_user_history(1)
        self.assertEqual(len(rows), 1)
        record_id = rows[0][0]

        self.assertEqual(
            History.get_record(record_id, 1),
            ('qr', '1500', '996555123456', 'Иван П.'),
        )
        self.assertIsNone(History.get_record(record_id, 2))

        History.delete_record(record_id, 1)
        self.assertEqual(History.get_user_history(1), [])

    def test_clear_user_history_only_for_current_user(self) -> None:
        History.save(1, 'qr', '100', '996555123456', 'Иван П.')
        History.save(1, 'number', '200', '996555123457', 'Пётр С.')
        History.save(2, 'qr', '300', '996555123458', 'Анна К.')

        deleted = History.clear_user_history(1)

        self.assertEqual(deleted, 2)
        self.assertEqual(History.get_user_history(1), [])
        rows = History.get_user_history(2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], '300')


if __name__ == '__main__':
    unittest.main()
