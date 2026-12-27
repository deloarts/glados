import pytest

from src.modules.fulfillment.application.services import phase_clock
from src.modules.fulfillment.application.services.phase_clock import PhaseClock


def test_summary_names_the_total_and_every_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = iter([10.0, 10.12, 10.5])
    monkeypatch.setattr(phase_clock.time, "perf_counter", lambda: next(ticks))

    clock = PhaseClock()
    clock.mark("read")
    clock.mark("engine")

    assert clock.summary() == "500ms (read 120, engine 380)"
