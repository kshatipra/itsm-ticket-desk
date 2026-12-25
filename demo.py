"""Fills tickets.db with a few invented tickets, so there is something to look at."""

from datetime import timedelta
from pathlib import Path

from desk.database import Database, now

if Path("tickets.db").exists():
    raise SystemExit("tickets.db already exists. Delete it first if you want fresh demo tickets.")

database = Database("tickets.db")
start = now() - timedelta(days=14)

done = database.open_ticket("Password reset", "Jonas", "low", "medium", start)
database.change_status(done, "in progress", start + timedelta(hours=1))
database.change_status(done, "resolved", start + timedelta(hours=2))
database.change_status(done, "closed", start + timedelta(days=1))

late = database.open_ticket("Nobody can print on floor 2", "Mira", "medium", "high", start)
database.change_status(late, "in progress", start + timedelta(hours=2))

waiting = database.open_ticket("Laptop is slow", "Ada", "low", "low", now() - timedelta(days=2))
database.change_status(waiting, "in progress", now() - timedelta(days=1))
database.change_status(waiting, "waiting", now() - timedelta(hours=3))

database.open_ticket("Test database is not reachable", "Test team", "high", "high", now())
database.open_ticket("Second monitor for a new colleague", "Emil", "low", "low", now())
database.close()
