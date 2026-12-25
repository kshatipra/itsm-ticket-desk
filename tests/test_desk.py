from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from desk.database import Database, NotAllowed
from desk.web import app

MONDAY = datetime(2026, 6, 1, 9, tzinfo=ZoneInfo("Europe/Berlin"))


@pytest.fixture
def database():
    database = Database(":memory:")
    yield database
    database.close()


def test_a_ticket_from_start_to_end(database):
    ticket = database.open_ticket("Printer", "Mira", "medium", "high", MONDAY)
    database.change_status(ticket, "in progress", MONDAY + timedelta(hours=1))
    database.change_status(ticket, "resolved", MONDAY + timedelta(hours=2))
    database.change_status(ticket, "closed", MONDAY + timedelta(hours=3))
    assert database.solved_in_time() == (1, 1)
    assert [line["text"] for line in database.history(ticket)] == [
        "opened with priority 2", "new -> in progress", "in progress -> resolved", "resolved -> closed"]


def test_steps_cannot_be_skipped(database):
    ticket = database.open_ticket("Printer", "Mira", "low", "low", MONDAY)
    with pytest.raises(NotAllowed):
        database.change_status(ticket, "closed", MONDAY)


def test_escalates_once_and_not_while_waiting(database):
    late = database.open_ticket("Printer", "Mira", "medium", "high", MONDAY)
    waiting = database.open_ticket("Laptop", "Ada", "medium", "high", MONDAY)
    database.change_status(waiting, "in progress", MONDAY)
    database.change_status(waiting, "waiting", MONDAY)
    next_week = MONDAY + timedelta(days=7)
    assert database.escalate_overdue(MONDAY) == []
    assert database.escalate_overdue(next_week) == [late]
    assert database.escalate_overdue(next_week) == []


def test_a_reopened_ticket_is_not_counted_as_solved(database):
    ticket = database.open_ticket("Printer", "Mira", "low", "low", MONDAY)
    for status in ("in progress", "resolved", "in progress"):
        database.change_status(ticket, status, MONDAY)
    assert database.solved_in_time() == (0, 0)


@pytest.fixture
def client(tmp_path):
    app.config["DATABASE"] = str(tmp_path / "test.db")
    return app.test_client()


FORM = {"title": "<b>Printer</b>", "reporter": "Mira", "impact": "high", "urgency": "high"}


def test_open_a_ticket_in_the_browser(client):
    page = client.post("/tickets", data=FORM, follow_redirects=True).text
    assert "priority 1" in page
    assert "<b>Printer" not in page  # user input is shown as text, never run as HTML


def test_bad_requests(client):
    assert client.get("/tickets/99").status_code == 404
    assert client.post("/tickets", data={**FORM, "impact": "huge"}).status_code == 400
    assert "Please fill in" in client.post("/tickets", data={}, follow_redirects=True).text
    client.post("/tickets", data=FORM)
    page = client.post("/tickets/1/status", data={"status": "closed"}, follow_redirects=True).text
    assert "cannot go from" in page
