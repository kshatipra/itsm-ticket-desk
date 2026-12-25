from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from desk import rules

BERLIN = ZoneInfo("Europe/Berlin")


def at(day, hour, minute=0, month=6):  # 1 June 2026 is a Monday
    return datetime(2026, month, day, hour, minute, tzinfo=BERLIN)


@pytest.mark.parametrize("start, hours, end", [
    (at(1, 9), 2, at(1, 11)),
    (at(1, 16), 2, at(2, 9)),      # over night
    (at(5, 16), 2, at(8, 9)),      # over the weekend
    (at(6, 12), 1, at(8, 9)),      # opened on a Saturday
    (at(1, 6), 1, at(1, 9)),       # opened before work
    (at(1, 20), 1, at(2, 9)),      # opened after work
    (at(1, 8), 9, at(1, 17)),      # exactly one day
    (at(1, 8), 45, at(5, 17)),     # exactly one week
])
def test_working_time(start, hours, end):
    assert rules.add_working_time(start, timedelta(hours=hours)) == end
    assert rules.working_time_between(start, end) == timedelta(hours=hours)


def test_priority_1_does_not_wait_for_the_morning():
    assert rules.deadline(1, at(6, 23)) == at(7, 3)


def test_priority_1_in_the_night_the_clocks_change():
    # On 29 March 2026 the clock jumps from 02:00 to 03:00, so four hours end at 05:00.
    assert rules.deadline(1, at(29, 0, month=3)).hour == 5


def test_waiting_moves_the_deadline():
    due = at(1, 16)
    # Waited from 10:00 to 13:00, so 3 more hours: 1 today, 2 tomorrow.
    assert rules.deadline_after_waiting(3, due, at(1, 10), at(1, 13)) == at(2, 10)


def test_every_combination_has_a_priority():
    assert {(i, u) for i in rules.LEVELS for u in rules.LEVELS} == set(rules.PRIORITY)
