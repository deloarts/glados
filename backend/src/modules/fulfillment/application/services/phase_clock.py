"""Splits a long operation's elapsed time into named phases for its log
line, so a slow run says which part was slow."""

import time


class PhaseClock:
    """Starts with its creation. Each mark closes the phase that ran since
    the previous one."""

    def __init__(self) -> None:
        self._started = self._last = time.perf_counter()
        self._phases: list[tuple[str, float]] = []

    def mark(self, phase: str) -> None:
        now = time.perf_counter()
        self._phases.append((phase, (now - self._last) * 1000))
        self._last = now

    def summary(self) -> str:
        """The total and every phase in milliseconds, in the order they ran."""
        phases = ", ".join(f"{name} {elapsed:.0f}" for name, elapsed in self._phases)
        return f"{(self._last - self._started) * 1000:.0f}ms ({phases})"
