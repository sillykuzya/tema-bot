import unittest

from botapp.ratelimit import SlidingWindowRateLimiter


class RateLimiterTest(unittest.TestCase):
    def test_allows_limit_then_blocks_with_retry_after(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=3, window_seconds=60)
        self.assertIsNone(limiter.try_acquire(1, now=100.0))
        self.assertIsNone(limiter.try_acquire(1, now=110.0))
        self.assertIsNone(limiter.try_acquire(1, now=120.0))
        retry = limiter.try_acquire(1, now=130.0)
        self.assertIsNotNone(retry)
        self.assertAlmostEqual(retry, 30.0)

    def test_allows_again_after_window(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60)
        self.assertIsNone(limiter.try_acquire(1, now=100.0))
        self.assertIsNotNone(limiter.try_acquire(1, now=130.0))
        self.assertIsNone(limiter.try_acquire(1, now=160.0))

    def test_keys_are_independent(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60)
        self.assertIsNone(limiter.try_acquire(1, now=0.0))
        self.assertIsNone(limiter.try_acquire(2, now=0.0))
        self.assertIsNotNone(limiter.try_acquire(1, now=1.0))

    def test_reset_single_and_all(self) -> None:
        limiter = SlidingWindowRateLimiter(limit=1, window_seconds=60)
        limiter.try_acquire(1, now=0.0)
        limiter.try_acquire(2, now=0.0)
        limiter.reset(1)
        self.assertIsNone(limiter.try_acquire(1, now=1.0))
        self.assertIsNotNone(limiter.try_acquire(2, now=1.0))
        limiter.reset()
        self.assertIsNone(limiter.try_acquire(1, now=2.0))


if __name__ == '__main__':
    unittest.main()
