"""Простой ограничитель частоты действий пользователя."""
from __future__ import annotations

import os
import threading
import time
from typing import Optional


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def _env_float(name: str, default: float, minimum: float = 1.0) -> float:
    try:
        return max(minimum, float(os.getenv(name, str(default))))
    except ValueError:
        return default


GENERATION_RATE_LIMIT = _env_int('GENERATION_RATE_LIMIT', 5)
GENERATION_RATE_WINDOW_SECONDS = float(
    _env_float('GENERATION_RATE_WINDOW_SECONDS', 60.0)
)


class SlidingWindowRateLimiter:
    """Не более ``limit`` событий на ключ за ``window_seconds`` секунд."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        if limit <= 0:
            raise ValueError("limit должен быть больше нуля")
        if window_seconds <= 0:
            raise ValueError("window_seconds должен быть больше нуля")
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[object, list[float]] = {}
        self._lock = threading.Lock()

    def try_acquire(
        self,
        key: object,
        now: Optional[float] = None,
    ) -> Optional[float]:
        """Регистрирует событие или возвращает секунды до следующей попытки."""
        timestamp = time.monotonic() if now is None else now
        with self._lock:
            events = [
                event
                for event in self._events.get(key, [])
                if timestamp - event < self.window_seconds
            ]
            if len(events) >= self.limit:
                self._events[key] = events
                return max(0.0, self.window_seconds - (timestamp - events[0]))
            events.append(timestamp)
            self._events[key] = events
            return None

    def reset(self, key: Optional[object] = None) -> None:
        with self._lock:
            if key is None:
                self._events.clear()
            else:
                self._events.pop(key, None)


generation_limiter = SlidingWindowRateLimiter(
    limit=GENERATION_RATE_LIMIT,
    window_seconds=GENERATION_RATE_WINDOW_SECONDS,
)
