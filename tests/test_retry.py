import time
import unittest

from streamguard import FIRST_TOKEN_TIMEOUT, IDLE_TIMEOUT, COMPLETE, Limits, Request
from streamguard.retry import read_with_retry

REQUEST = Request("m", "hello")
LIMITS = Limits(first_token=0.1, idle=0.1, total=1.0)


class Flaky:
    """First call stalls before any chunk; later calls answer at once."""

    def __init__(self, stall_calls=1):
        self.calls = 0
        self._stall_calls = stall_calls

    def stream(self, request):
        self.calls += 1
        if self.calls <= self._stall_calls:
            time.sleep(0.3)
        yield "answer"


class ReadWithRetryTest(unittest.TestCase):
    def test_retries_a_first_token_timeout(self):
        provider = Flaky()
        result, attempts = read_with_retry(provider, REQUEST, LIMITS)
        self.assertEqual((result.status, result.text, attempts), (COMPLETE, "answer", 2))

    def test_gives_up_after_the_attempt_budget(self):
        result, attempts = read_with_retry(Flaky(stall_calls=5), REQUEST, LIMITS, attempts=2)
        self.assertEqual((result.status, attempts), (FIRST_TOKEN_TIMEOUT, 2))

    def test_never_retries_after_text_was_emitted(self):
        class Stalls:
            calls = 0

            def stream(self, request):
                Stalls.calls += 1
                yield "half"
                time.sleep(0.3)
                yield "never"

        result, attempts = read_with_retry(Stalls(), REQUEST, LIMITS, attempts=3)
        self.assertEqual((result.status, result.text, attempts), (IDLE_TIMEOUT, "half", 1))
        self.assertEqual(Stalls.calls, 1)

    def test_attempts_must_be_positive(self):
        with self.assertRaisesRegex(ValueError, "got 0"):
            read_with_retry(Flaky(), REQUEST, LIMITS, attempts=0)


if __name__ == "__main__":
    unittest.main()
