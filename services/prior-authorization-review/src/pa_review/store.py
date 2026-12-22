"""SQLite store with an append-only audit trail (NFR-009, AD-007)."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
  case_id TEXT PRIMARY KEY, status TEXT NOT NULL, request TEXT NOT NULL, submitted_by TEXT NOT NULL,
  submitted_at TEXT NOT NULL, error TEXT);
CREATE TABLE IF NOT EXISTS documents (
  case_id TEXT NOT NULL REFERENCES cases(case_id), doc_id TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL,
  effective_date TEXT, content TEXT NOT NULL, PRIMARY KEY (case_id, doc_id));
CREATE TABLE IF NOT EXISTS recommendations (
  case_id TEXT PRIMARY KEY REFERENCES cases(case_id), body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS signoffs (
  case_id TEXT PRIMARY KEY REFERENCES cases(case_id), clinician_id TEXT NOT NULL, action TEXT NOT NULL,
  final_outcome TEXT NOT NULL, reason TEXT, signed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, event TEXT NOT NULL, actor TEXT NOT NULL,
  detail TEXT NOT NULL, prompt_version TEXT, model_id TEXT, created_at TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
CREATE TABLE IF NOT EXISTS case_memory (
  case_id TEXT PRIMARY KEY REFERENCES cases(case_id), summary TEXT NOT NULL DEFAULT '', findings TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS thread_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL REFERENCES cases(case_id), role TEXT NOT NULL,
  text TEXT NOT NULL, compacted INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
"""


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Store:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self.connect() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    # ---------- cases ----------
    def next_case_id(self) -> str:
        day = datetime.now(UTC).strftime("%Y%m%d")
        with self._lock, self.connect() as con:
            con.execute("INSERT INTO counters VALUES (?, 1) ON CONFLICT(name) DO UPDATE SET value = value + 1", (day,))
            n = con.execute("SELECT value FROM counters WHERE name=?", (day,)).fetchone()[0]
        return f"PA-{day}-{n:04d}"

    def create_case(self, case_id: str, request: dict, documents: list[dict], actor: str, status: str = "intake") -> None:
        with self.connect() as con:
            con.execute("INSERT INTO cases VALUES (?,?,?,?,?,NULL)", (case_id, status, json.dumps(request), actor, now()))
            con.executemany("INSERT INTO documents VALUES (?,?,?,?,?,?)", [
                (case_id, d["doc_id"], d["kind"], d["title"], d.get("effective_date"), d["content"]) for d in documents])

    def set_status(self, case_id: str, status: str, error: str | None = None) -> None:
        with self.connect() as con:
            con.execute("UPDATE cases SET status=?, error=? WHERE case_id=?", (status, error, case_id))

    def get_case(self, case_id: str) -> dict | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM cases WHERE case_id=?", (case_id,)).fetchone()
            if not row:
                return None
            rec = con.execute("SELECT body FROM recommendations WHERE case_id=?", (case_id,)).fetchone()
            so = con.execute("SELECT * FROM signoffs WHERE case_id=?", (case_id,)).fetchone()
        signoff = None
        if so:
            signoff = {k: so[k] for k in ("clinician_id", "action", "final_outcome", "reason", "signed_at")}
        return {"case_id": row["case_id"], "status": row["status"], "request": json.loads(row["request"]),
                "recommendation": json.loads(rec["body"]) if rec else None, "signoff": signoff, "error": row["error"]}

    def documents(self, case_id: str) -> list[dict]:
        with self.connect() as con:
            return [dict(r) for r in con.execute("SELECT * FROM documents WHERE case_id=? ORDER BY rowid", (case_id,))]

    def save_recommendation(self, case_id: str, body: dict) -> None:
        with self.connect() as con:
            con.execute("INSERT OR REPLACE INTO recommendations VALUES (?,?,?)", (case_id, json.dumps(body), now()))
            con.execute("UPDATE cases SET status='pending_signoff', error=NULL WHERE case_id=?", (case_id,))

    def sign_off(self, case_id: str, clinician_id: str, action: str, final_outcome: str, reason: str | None) -> bool:
        """Atomically finalise a pending case. Returns False if it was not pending."""
        with self.connect() as con:
            cur = con.execute("UPDATE cases SET status='final' WHERE case_id=? AND status='pending_signoff'", (case_id,))
            if cur.rowcount != 1:
                return False
            con.execute("INSERT INTO signoffs VALUES (?,?,?,?,?,?)", (case_id, clinician_id, action, final_outcome, reason, now()))
        return True

    # ---------- audit ----------
    def audit(self, case_id: str, event: str, actor: str, detail: dict[str, Any] | None = None,
              prompt_version: str | None = None, model_id: str | None = None) -> None:
        with self.connect() as con:
            con.execute("INSERT INTO audit (case_id, event, actor, detail, prompt_version, model_id, created_at) VALUES (?,?,?,?,?,?,?)",
                        (case_id, event, actor, json.dumps(detail or {}, default=str), prompt_version, model_id, now()))

    def audit_events(self, case_id: str) -> list[dict]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM audit WHERE case_id=? ORDER BY seq", (case_id,)).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    # ---------- thread and memory ----------
    def add_message(self, case_id: str, role: str, text: str) -> None:
        with self.connect() as con:
            con.execute("INSERT INTO thread_messages (case_id, role, text, created_at) VALUES (?,?,?,?)", (case_id, role, text, now()))

    def messages(self, case_id: str, include_compacted: bool = False) -> list[dict]:
        sql = "SELECT * FROM thread_messages WHERE case_id=?" + ("" if include_compacted else " AND compacted=0") + " ORDER BY id"
        with self.connect() as con:
            return [dict(r) for r in con.execute(sql, (case_id,))]

    def mark_compacted(self, ids: list[int]) -> None:
        with self.connect() as con:
            con.executemany("UPDATE thread_messages SET compacted=1 WHERE id=?", [(i,) for i in ids])

    def memory(self, case_id: str) -> dict:
        with self.connect() as con:
            r = con.execute("SELECT * FROM case_memory WHERE case_id=?", (case_id,)).fetchone()
        return {"summary": r["summary"], "findings": json.loads(r["findings"])} if r else {"summary": "", "findings": []}

    def save_memory(self, case_id: str, summary: str, findings: list[str]) -> None:
        with self.connect() as con:
            con.execute("INSERT INTO case_memory VALUES (?,?,?,?) ON CONFLICT(case_id) DO UPDATE SET summary=excluded.summary, "
                        "findings=excluded.findings, updated_at=excluded.updated_at", (case_id, summary, json.dumps(findings), now()))
