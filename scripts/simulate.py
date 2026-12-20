"""Replay scripted streams through the guard and print one row per outcome."""

from streamguard import FakeStreamProvider, Limits, Request, read_stream

LIMITS = Limits(first_token=0.2, idle=0.1, total=0.5)
REQUEST = Request("fake", "summarise the incident")

# (name, script of (delay_seconds, text), expected status)
SCENARIOS = [
    ("fast answer", [(0.0, "All "), (0.0, "clear.")], "complete"),
    ("slow first token", [(0.4, "late")], "first_token_timeout"),
    ("stall mid-answer", [(0.0, "Root cause: "), (0.4, "disk")], "idle_timeout"),
    ("steady trickle", [(0.06, "w")] * 20, "total_timeout"),
]


def main() -> int:
    print(f"limits: first_token={LIMITS.first_token}s idle={LIMITS.idle}s total={LIMITS.total}s")
    print(f"{'scenario':<18}{'status':<22}{'chunks':>6}  text")
    failures = 0
    for name, script, expected in SCENARIOS:
        result = read_stream(FakeStreamProvider(script), REQUEST, LIMITS)
        mark = "" if result.status == expected else f"  (expected {expected})"
        failures += result.status != expected
        print(f"{name:<18}{result.status:<22}{result.chunks:>6}  {result.text[:24]!r}{mark}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
