"""Хранилище истории генераций (SQLite)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator, Optional

from .config import HISTORY_DB_PATH

HistoryRow = tuple[int, str, str, str, str, str]
RecordRow = tuple[str, str, str, str]


class History:
    DB_PATH: str = HISTORY_DB_PATH

    @classmethod
    @contextmanager
    def _connect(cls) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(cls.DB_PATH, timeout=10)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @classmethod
    def init(cls) -> None:
        with cls._connect() as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('''
                CREATE TABLE IF NOT EXISTS generations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    mode TEXT,
                    amount TEXT,
                    phone TEXT,
                    name TEXT,
                    timestamp TEXT
                )
            ''')
            conn.execute(
                'CREATE INDEX IF NOT EXISTS idx_generations_user_timestamp '
                'ON generations(user_id, timestamp DESC)'
            )

    @classmethod
    def save(
        cls,
        user_id: int,
        mode: str,
        amount: str,
        phone: str,
        name: str,
    ) -> None:
        with cls._connect() as conn:
            conn.execute(
                'INSERT INTO generations (user_id, mode, amount, phone, name, timestamp) '
                'VALUES (?, ?, ?, ?, ?, ?)',
                (user_id, mode, amount, phone, name, datetime.now().isoformat()),
            )

    @classmethod
    def get_user_history(cls, user_id: int, limit: int = 10) -> list[HistoryRow]:
        with cls._connect() as conn:
            cursor = conn.execute(
                'SELECT id, mode, amount, phone, name, timestamp '
                'FROM generations WHERE user_id=? '
                'ORDER BY timestamp DESC, id DESC LIMIT ?',
                (user_id, limit),
            )
            return cursor.fetchall()

    @classmethod
    def get_record(cls, record_id: int, user_id: int) -> Optional[RecordRow]:
        with cls._connect() as conn:
            cursor = conn.execute(
                'SELECT mode, amount, phone, name '
                'FROM generations WHERE id=? AND user_id=?',
                (record_id, user_id),
            )
            return cursor.fetchone()

    @classmethod
    def delete_record(cls, record_id: int, user_id: int) -> None:
        with cls._connect() as conn:
            conn.execute(
                'DELETE FROM generations WHERE id=? AND user_id=?',
                (record_id, user_id),
            )

    @classmethod
    def clear_user_history(cls, user_id: int) -> int:
        with cls._connect() as conn:
            cursor = conn.execute(
                'DELETE FROM generations WHERE user_id=?',
                (user_id,),
            )
            return cursor.rowcount
