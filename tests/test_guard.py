import unittest

from streamguard import (
    COMPLETE,
    ERROR,
    FIRST_TOKEN_TIMEOUT,
    IDLE_TIMEOUT,
    TOTAL_TIMEOUT,
    FakeStreamProvider,
    Limits,
    Request,
    read_stream,
)

REQUEST = Request("m", "hello")
LIMITS = Limits(first_token=0.2, idle=0.1, total=1.0)


class ReadStreamTest(unittest.TestCase):
    def test_complete_stream_joins_chunks(self):
        provider = FakeStreamProvider([(0.0, "Hel"), (0.0, "lo")])
        result = read_stream(provider, REQUEST, LIMITS)
        self.assertEqual((result.status, result.text, result.chunks), (COMPLETE, "Hello", 2))

    def test_slow_first_token_times_out_with_no_text(self):
        provider = FakeStreamProvider([(0.5, "late")])
        result = read_stream(provider, REQUEST, LIMITS)
        self.assertEqual((result.status, result.text), (FIRST_TOKEN_TIMEOUT, ""))
        self.assertLess(result.elapsed, 0.4)

    def test_stall_after_first_chunk_is_an_idle_timeout_with_partial_text(self):
        provider = FakeStreamProvider([(0.0, "part"), (0.5, "rest")])
        result = read_stream(provider, REQUEST, LIMITS)
        self.assertEqual((result.status, result.text), (IDLE_TIMEOUT, "part"))

    def test_steady_slow_stream_hits_the_total_cap(self):
        provider = FakeStreamProvider([(0.05, "x")] * 40)
        result = read_stream(provider, REQUEST, Limits(first_token=0.2, idle=0.1, total=0.3))
        self.assertEqual(result.status, TOTAL_TIMEOUT)
        self.assertGreater(result.chunks, 2)
        self.assertLess(result.elapsed, 0.5)

    def test_provider_error_keeps_text_and_names_the_failure(self):
        class Broken:
            def stream(self, request):
                yield "ok"
                raise ConnectionError("reset by peer")

        result = read_stream(Broken(), REQUEST, LIMITS)
        self.assertEqual((result.status, result.text), (ERROR, "ok"))
        self.assertEqual(result.error, "ConnectionError: reset by peer")

    def test_error_before_the_stream_starts_is_reported(self):
        class Refusing:
            def stream(self, request):
                raise PermissionError("bad key")

        result = read_stream(Refusing(), REQUEST, LIMITS)
        self.assertEqual((result.status, result.error), (ERROR, "PermissionError: bad key"))

    def test_limits_must_be_positive(self):
        with self.assertRaisesRegex(ValueError, "idle timeout must be positive, got 0"):
            Limits(first_token=1, idle=0, total=1)


if __name__ == "__main__":
    unittest.main()
