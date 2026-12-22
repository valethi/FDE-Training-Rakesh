"""All SQL lives here."""

import sqlite3
from datetime import datetime
from pathlib import Path

from .domain import APPROVAL_LIMIT_PENCE, Job, Role, Status, User

MIGRATIONS = Path(__file__).parent.parent / "migrations"
JOB_COLUMNS = "id, description, cost_pence, is_emergency, status"


def connect(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def migrate(connection: sqlite3.Connection, up_to: int | None = None) -> None:
    """Apply the migrations that haven't run yet, in order."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    for script in sorted(MIGRATIONS.glob("*.sql")):
        number = int(script.name.split("_")[0])
        if number <= version or (up_to is not None and number > up_to):
            continue
        sql = script.read_text(encoding="utf-8")
        try:
            connection.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = {number};\nCOMMIT;")
        except sqlite3.Error:
            connection.rollback()
            raise


def _job(row: tuple) -> Job:
    return Job(row[0], row[1], row[2], bool(row[3]), Status(row[4]))


class Repository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def user_for_session(self, token_hash: str, now: datetime) -> User | None:
        row = self._db.execute(
            "SELECT u.id, u.name, u.role FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (token_hash, now.isoformat()),
        ).fetchone()
        return User(row[0], row[1], Role(row[2])) if row else None

    def add_job(self, description: str, cost_pence: int, is_emergency: bool, status: Status) -> Job:
        cursor = self._db.execute(
            "INSERT INTO jobs (description, cost_pence, is_emergency, status) VALUES (?, ?, ?, ?)",
            (description, cost_pence, int(is_emergency), status),
        )
        return Job(cursor.lastrowid, description, cost_pence, is_emergency, status)

    def job(self, job_id: int) -> Job | None:
        row = self._db.execute(f"SELECT {JOB_COLUMNS} FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _job(row) if row else None

    def jobs(self) -> list[Job]:
        return [_job(row) for row in self._db.execute(f"SELECT {JOB_COLUMNS} FROM jobs ORDER BY id")]

    def emergencies_over_limit(self) -> list[Job]:
        rows = self._db.execute(
            f"SELECT {JOB_COLUMNS} FROM jobs WHERE is_emergency = 1 AND cost_pence > ? ORDER BY id",
            (APPROVAL_LIMIT_PENCE,),
        )
        return [_job(row) for row in rows]

    def change_status(self, job_id: int, expected: Status, new: Status) -> bool:
        """Change the status only if it is still `expected`, so two requests can't both win."""
        cursor = self._db.execute(
            "UPDATE jobs SET status = ? WHERE id = ? AND status = ?", (new, job_id, expected)
        )
        return cursor.rowcount == 1

    def add_decision(
        self, job_id: int, decision: str, reason: str | None, decided_by: int, decided_at: datetime
    ) -> None:
        self._db.execute(
            "INSERT INTO approval_decisions (job_id, decision, reason, decided_by, decided_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (job_id, decision, reason, decided_by, decided_at.isoformat()),
        )
