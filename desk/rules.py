"""The service desk rules: priority, deadlines and which status may follow which."""

from datetime import datetime, time, timedelta, timezone

LEVELS = ["high", "medium", "low"]

# Priority = how many people are hit (impact) and how fast it must be fixed (urgency).
PRIORITY = {
    ("high", "high"): 1, ("high", "medium"): 2, ("high", "low"): 3,
    ("medium", "high"): 2, ("medium", "medium"): 3, ("medium", "low"): 4,
    ("low", "high"): 3, ("low", "medium"): 4, ("low", "low"): 5,
}

# Time until a ticket must be solved. This is the SLA (service level agreement).
# Priority 1 counts around the clock, the others only during working hours.
TIME_TO_SOLVE = {
    1: timedelta(hours=4),
    2: timedelta(hours=8),
    3: timedelta(hours=24),
    4: timedelta(hours=40),
    5: timedelta(hours=80),
}

NEXT_STATUS = {
    "new": ["in progress"],
    "in progress": ["waiting", "resolved"],
    "waiting": ["in progress"],           # waiting for the person who reported it
    "resolved": ["in progress", "closed"],  # back to "in progress" if it is not really fixed
    "closed": [],
}

OPENING, CLOSING = time(8), time(17)


def working_hours(day: datetime) -> tuple[datetime, datetime] | None:
    """Opening and closing time on that day, or None on Saturday and Sunday."""
    if day.weekday() >= 5:
        return None
    return (datetime.combine(day, OPENING, day.tzinfo), datetime.combine(day, CLOSING, day.tzinfo))


def next_midnight(moment: datetime) -> datetime:
    return datetime.combine(moment + timedelta(days=1), time(0), moment.tzinfo)


def add_working_time(start: datetime, amount: timedelta) -> datetime:
    """Example: Friday 16:00 plus 2 hours is Monday 09:00."""
    moment = start
    while True:
        hours = working_hours(moment)
        if hours and moment < hours[1]:
            moment = max(moment, hours[0])
            left_today = hours[1] - moment
            if amount <= left_today:
                return moment + amount
            amount -= left_today
        moment = next_midnight(moment)


def working_time_between(start: datetime, end: datetime) -> timedelta:
    total = timedelta()
    day = start
    while day < end:
        hours = working_hours(day)
        if hours:
            total += max(timedelta(), min(end, hours[1]) - max(day, hours[0]))
        day = next_midnight(day)
    return total


def deadline(priority: int, start: datetime) -> datetime:
    if priority == 1:
        # Through UTC, so that the night the clocks change is counted correctly.
        return (start.astimezone(timezone.utc) + TIME_TO_SOLVE[1]).astimezone(start.tzinfo)
    return add_working_time(start, TIME_TO_SOLVE[priority])


def deadline_after_waiting(priority: int, old_deadline: datetime,
                           wait_start: datetime, now: datetime) -> datetime:
    """The clock stands still while we wait for the user, so the deadline moves later."""
    if priority == 1:
        waited = now.astimezone(timezone.utc) - wait_start.astimezone(timezone.utc)
        return (old_deadline.astimezone(timezone.utc) + waited).astimezone(old_deadline.tzinfo)
    return add_working_time(old_deadline, working_time_between(wait_start, now))
