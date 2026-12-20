# llm-stream-idle-timeout

Timeout guard for streamed LLM completions. A single request timeout is the wrong tool for a
stream: a model can take a long time to produce a first token, then go quiet mid-answer. This
guard applies three separate limits and keeps whatever text arrived before a limit fired.

- first-token timeout: no chunk arrived after the request was sent
- idle timeout: the gap between two chunks grew too long
- total timeout: wall-clock cap for the whole stream

Stdlib Python, no network. Every model call goes through a small provider interface and the
tests use a deterministic fake stream.

## Design decisions

- The stream is read in a worker thread and handed over through a queue, so a provider that
  blocks inside `next()` cannot block the caller past its deadline.
- A timeout returns a result with the partial text and a status instead of raising. The caller
  decides whether a half answer is usable; the guard never presents it as complete.
- Only a first-token timeout is safe to retry automatically: nothing was shown to anyone yet.

## Usage

    from streamguard import FakeStreamProvider, Limits, Request, read_stream

    limits = Limits(first_token=10, idle=5, total=60)
    result = read_stream(FakeStreamProvider([(0, "Hello"), (0, " world")]), Request("m", "hi"), limits)
    print(result.status, result.text)

`read_with_retry` wraps the same call and resends only when the stream produced no text.
Any object with a `stream(request) -> Iterator[str]` method works as a provider.

## Validate

    make validate

Runs 11 unit tests and `scripts/simulate.py`, which replays four scripted streams against the
fake provider (timings are real sleeps of 0.4 s or less, so the run takes about two seconds):

    scenario          status                chunks  text
    fast answer       complete                   2  'All clear.'
    slow first token  first_token_timeout        0  ''
    stall mid-answer  idle_timeout               1  'Root cause: '
    steady trickle    total_timeout              8  'wwwwwwww'

These rows come from fake-provider fixtures. The trickle chunk count depends on scheduler
timing and can vary by one or two. No real model was called.
