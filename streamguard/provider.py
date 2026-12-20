"""Provider seam: every streamed model call goes through ``StreamProvider.stream``."""

import time
from dataclasses import dataclass
from typing import Iterator, Protocol, Sequence, Tuple


@dataclass(frozen=True)
class Request:
    model: str
    prompt: str


class StreamProvider(Protocol):
    def stream(self, request: Request) -> Iterator[str]: ...


class FakeStreamProvider:
    """Replays a script of ``(delay_seconds, text)`` steps for every request."""

    def __init__(self, script: Sequence[Tuple[float, str]]) -> None:
        self._script = tuple(script)
        self.calls = 0

    def stream(self, request: Request) -> Iterator[str]:
        self.calls += 1
        for delay, text in self._script:
            time.sleep(delay)
            yield text
