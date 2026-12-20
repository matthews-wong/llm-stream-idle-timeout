"""Read a stream under first-token, idle and total deadlines."""

import queue
import threading
import time
from dataclasses import dataclass
from typing import List, Optional

from .provider import Request, StreamProvider

COMPLETE = "complete"
FIRST_TOKEN_TIMEOUT = "first_token_timeout"
IDLE_TIMEOUT = "idle_timeout"
TOTAL_TIMEOUT = "total_timeout"
ERROR = "error"


@dataclass(frozen=True)
class Limits:
    first_token: float
    idle: float
    total: float

    def __post_init__(self) -> None:
        for name in ("first_token", "idle", "total"):
            value = getattr(self, name)
            if value <= 0:
                raise ValueError(f"{name} timeout must be positive, got {value!r}")


@dataclass(frozen=True)
class StreamResult:
    status: str
    text: str
    chunks: int
    elapsed: float
    error: Optional[str] = None


def read_stream(provider: StreamProvider, request: Request, limits: Limits) -> StreamResult:
    events: "queue.Queue[tuple]" = queue.Queue()
    stop = threading.Event()

    def pump() -> None:
        stream = None
        try:
            stream = provider.stream(request)
            for chunk in stream:
                if stop.is_set():
                    return
                events.put(("chunk", chunk))
            events.put(("done", None))
        except Exception as exc:  # provider failures are reported, not raised
            events.put(("error", f"{type(exc).__name__}: {exc}"))
        finally:
            # Closing here, in the owning thread, is the only safe place to do it.
            close = getattr(stream, "close", None) if stream is not None else None
            if close is not None:
                close()

    started = time.monotonic()
    deadline = started + limits.total
    parts: List[str] = []
    threading.Thread(target=pump, daemon=True).start()

    def finish(status: str, error: Optional[str] = None) -> StreamResult:
        stop.set()
        return StreamResult(status, "".join(parts), len(parts), time.monotonic() - started, error)

    while True:
        gap = limits.idle if parts else limits.first_token
        wait = min(gap, deadline - time.monotonic())
        try:
            kind, value = events.get(timeout=max(wait, 0))
        except queue.Empty:
            if time.monotonic() >= deadline:
                return finish(TOTAL_TIMEOUT)
            return finish(IDLE_TIMEOUT if parts else FIRST_TOKEN_TIMEOUT)
        if kind == "chunk":
            parts.append(value)
        elif kind == "done":
            return finish(COMPLETE)
        else:
            return finish(ERROR, value)
