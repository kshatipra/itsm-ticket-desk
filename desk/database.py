"""Saves tickets and their history in SQLite. Every change also adds a line to the history."""

import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from desk import rules

ZONE = ZoneInfo("Europe/Berlin")

TABLES = """
CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY,
    title       TEXT NOT NULL,
    reporter    TEXT NOT NULL,
    impact      TEXT NOT NULL,
    urgency     TEXT NOT NULL,
    priority    INTEGER NOT NULL,
    status      TEXT NOT NULL,
    opened_at   TEXT NOT NULL,
    due_at      TEXT NOT NULL,
    waiting_at  TEXT,               -- since when we are waiting for the reporter
    resolved_at TEXT,
    escalated   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS history (
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    at        TEXT NOT NULL,
    text      TEXT NOT NULL
);
"""


class NotAllowed(Exception):
    """The rules don't allow this change."""


def now() -> datetime:
    return datetime.now(ZONE).replace(microsecond=0)


def to_text(moment: datetime) -> str:
    return moment.isoformat()


def from_text(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(ZONE)


class Database:
    def __init__(self, path: str):
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(TABLES)

    def close(self) -> None:
        self.connection.close()

    def _remember(self, ticket_id: int, at: datetime, text: str) -> None:
        self.connection.execute("INSERT INTO history VALUES (?, ?, ?)", (ticket_id, to_text(at), text))

    def open_ticket(self, title: str, reporter: str, impact: str, urgency: str, at: datetime) -> int:
        priority = rules.PRIORITY[impact, urgency]
        due = rules.deadline(priority, at)
        with self.connection:
            ticket_id = self.connection.execute(
                "INSERT INTO tickets (title, reporter, impact, urgency, priority, status, opened_at, due_at)"
                " VALUES (?, ?, ?, ?, ?, 'new', ?, ?)",
                (title, reporter, impact, urgency, priority, to_text(at), to_text(due))).lastrowid
            self._remember(ticket_id, at, f"opened with priority {priority}")
        return ticket_id

    def get(self, ticket_id: int) -> sqlite3.Row | None:
        return self.connection.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()

    def history(self, ticket_id: int) -> list[sqlite3.Row]:
        return self.connection.execute(
            "SELECT at, text FROM history WHERE ticket_id = ? ORDER BY rowid", (ticket_id,)).fetchall()

    def all_tickets(self) -> list[sqlite3.Row]:
        """Open tickets first, the most important ones at the top."""
        return self.connection.execute(
            "SELECT * FROM tickets ORDER BY status IN ('resolved', 'closed'), priority, id").fetchall()

    def change_status(self, ticket_id: int, status: str, at: datetime) -> None:
        ticket = self.get(ticket_id)
        if status not in rules.NEXT_STATUS[ticket["status"]]:
            raise NotAllowed(f"A ticket cannot go from {ticket['status']!r} to {status!r}.")
        due = from_text(ticket["due_at"])
        if ticket["status"] == "waiting":
            due = rules.deadline_after_waiting(
                ticket["priority"], due, from_text(ticket["waiting_at"]), at)
        with self.connection:
            self.connection.execute(
                "UPDATE tickets SET status = ?, due_at = ?, waiting_at = ?, resolved_at = ? WHERE id = ?",
                (status, to_text(due),
                 to_text(at) if status == "waiting" else None,
                 to_text(at) if status == "resolved" else
                 ticket["resolved_at"] if status == "closed" else None,
                 ticket_id))
            self._remember(ticket_id, at, f"{ticket['status']} -> {status}")

    def escalate_overdue(self, at: datetime) -> list[int]:
        """Marks tickets that missed their deadline. Each ticket is escalated only once."""
        rows = self.connection.execute(
            "SELECT id FROM tickets WHERE status IN ('new', 'in progress') AND NOT escalated"
            " AND unixepoch(due_at) < unixepoch(?)", (to_text(at),)).fetchall()
        ids = [row["id"] for row in rows]
        with self.connection:
            for ticket_id in ids:
                self.connection.execute("UPDATE tickets SET escalated = 1 WHERE id = ?", (ticket_id,))
                self._remember(ticket_id, at, "deadline missed, escalated to the team lead")
        return ids

    def solved_in_time(self) -> tuple[int, int]:
        """How many solved tickets met their deadline, and how many were solved in total."""
        row = self.connection.execute(
            "SELECT COALESCE(SUM(unixepoch(resolved_at) <= unixepoch(due_at)), 0), COUNT(*)"
            " FROM tickets WHERE resolved_at IS NOT NULL").fetchone()
        return row[0], row[1]
