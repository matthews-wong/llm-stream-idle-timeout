"""Retry a stream that produced nothing; never replay one that already emitted text."""

from typing import Tuple

from .guard import ERROR, FIRST_TOKEN_TIMEOUT, Limits, StreamResult, read_stream
from .provider import Request, StreamProvider

# An error before any chunk is as safe to resend as a first-token timeout.
RETRYABLE = (FIRST_TOKEN_TIMEOUT, ERROR)


def read_with_retry(
    provider: StreamProvider, request: Request, limits: Limits, attempts: int = 2
) -> Tuple[StreamResult, int]:
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts!r}")
    for attempt in range(1, attempts + 1):
        result = read_stream(provider, request, limits)
        if result.status not in RETRYABLE or result.chunks > 0:
            return result, attempt
    return result, attempts
