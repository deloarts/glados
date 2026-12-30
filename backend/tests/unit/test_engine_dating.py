"""timed_engine_run turns whatever stops a run into a failure it can report,
so the last dates stay and the next recompute runs."""

import pytest

from src.modules.fulfillment.application.use_cases.production_schedule.engine_dating import (
    timed_engine_run,
)
from src.modules.fulfillment.domain.errors import NoWorkingTimeError


def test_a_rule_that_refuses_a_calendar_is_a_failed_run() -> None:
    def run(should_stop):
        raise NoWorkingTimeError("No working time found.")

    dating = timed_engine_run(run, budget_seconds=5)

    assert dating.result is None
    assert dating.failure is not None
    assert (dating.failure.kind, dating.failure.detail) == ("error", "No working time found.")


def test_a_programming_error_still_surfaces() -> None:
    def run(should_stop):
        raise ZeroDivisionError

    with pytest.raises(ZeroDivisionError):
        timed_engine_run(run, budget_seconds=5)
