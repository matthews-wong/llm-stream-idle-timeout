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
