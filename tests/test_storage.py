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


if __name__ == '__main__':
    unittest.main()
