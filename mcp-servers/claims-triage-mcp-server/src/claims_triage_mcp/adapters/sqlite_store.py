"""SQLite implementation of every adapter port, plus confirm tokens and the audit log (AD-003 – AD-005).

Each operation opens its own short-lived connection, so calls are safe from worker threads.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from claims_triage_mcp.adapters.ports import (
    ClaimantRecord,
    ClaimRecord,
    CoverageRecord,
    DocumentRecord,
    FraudIndicatorRecord,
    LineItemRecord,
    NoteRecord,
    PolicyRecord,
    QueueRecord,
    TokenRecord,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (
  policy_number TEXT PRIMARY KEY, insured TEXT NOT NULL, lob TEXT NOT NULL,
  effective_from TEXT NOT NULL, effective_to TEXT NOT NULL,
  coverages TEXT NOT NULL, exclusions TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS claimants (
  claimant_id TEXT PRIMARY KEY, name TEXT NOT NULL, ssn_tax_id TEXT NOT NULL,
  bank_account TEXT NOT NULL, contact TEXT);
CREATE TABLE IF NOT EXISTS queues (
  queue_id TEXT PRIMARY KEY, name TEXT NOT NULL, lob TEXT, routing_rules TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS claims (
  claim_id TEXT PRIMARY KEY, policy_number TEXT NOT NULL REFERENCES policies(policy_number),
  claimant_id TEXT NOT NULL REFERENCES claimants(claimant_id), lob TEXT NOT NULL,
  loss_date TEXT NOT NULL, loss_type TEXT, reported_date TEXT NOT NULL, status TEXT NOT NULL,
  queue_id TEXT REFERENCES queues(queue_id), total_amount TEXT NOT NULL, outcome TEXT);
CREATE INDEX IF NOT EXISTS ix_claims_claimant ON claims(claimant_id);
CREATE TABLE IF NOT EXISTS line_items (
  line_id TEXT NOT NULL, claim_id TEXT NOT NULL REFERENCES claims(claim_id),
  description TEXT NOT NULL, amount TEXT NOT NULL, vendor TEXT, PRIMARY KEY (claim_id, line_id));
CREATE INDEX IF NOT EXISTS ix_line_items_vendor ON line_items(vendor);
CREATE TABLE IF NOT EXISTS documents (
  document_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES claims(claim_id),
  file_name TEXT NOT NULL, content BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS fraud_indicators (
  indicator_id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, severity TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notes (
  note_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES claims(claim_id), author_id TEXT NOT NULL,
  created_at TEXT NOT NULL, text TEXT NOT NULL, idempotency_key TEXT,
  UNIQUE (claim_id, idempotency_key));
CREATE TABLE IF NOT EXISTS confirm_tokens (
  token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, tool TEXT NOT NULL, args_hash TEXT NOT NULL,
  issued_at TEXT NOT NULL, expires_at TEXT NOT NULL, used_at TEXT, revoked_at TEXT);
CREATE TABLE IF NOT EXISTS audit (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, audit_id TEXT UNIQUE NOT NULL, trace_id TEXT,
  user_id TEXT NOT NULL, role TEXT NOT NULL, tool TEXT NOT NULL, claim_id TEXT,
  masked_args TEXT NOT NULL, rationale TEXT, prev_queue TEXT, new_queue TEXT,
  outcome TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
  BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
"""


class SqliteStore:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=5, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def is_empty(self) -> bool:
        with self.connect() as con:
            return con.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0

    # ---------- claims ----------
    def _claim_from_row(self, con: sqlite3.Connection, row: sqlite3.Row) -> ClaimRecord:
        items = tuple(
            LineItemRecord(r["line_id"], r["claim_id"], r["description"], r["amount"], r["vendor"])
            for r in con.execute("SELECT * FROM line_items WHERE claim_id=? ORDER BY line_id", (row["claim_id"],))
        )
        docs = tuple(
            r[0]
            for r in con.execute("SELECT document_id FROM documents WHERE claim_id=? ORDER BY document_id", (row["claim_id"],))
        )
        return ClaimRecord(
            claim_id=row["claim_id"], policy_number=row["policy_number"], claimant_id=row["claimant_id"],
            lob=row["lob"], loss_date=row["loss_date"], loss_type=row["loss_type"],
            reported_date=row["reported_date"], status=row["status"], queue_id=row["queue_id"],
            total_amount=row["total_amount"], outcome=row["outcome"], line_items=items, document_ids=docs,
        )

    def get_claim(self, claim_id: str) -> ClaimRecord | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM claims WHERE claim_id=?", (claim_id,)).fetchone()
            return self._claim_from_row(con, row) if row else None

    def get_claimant(self, claimant_id: str) -> ClaimantRecord | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM claimants WHERE claimant_id=?", (claimant_id,)).fetchone()
            return ClaimantRecord(r["claimant_id"], r["name"], r["ssn_tax_id"], r["bank_account"], r["contact"]) if r else None

    def claims_for_claimant(self, claimant_id: str, since: str) -> list[ClaimRecord]:
        with self.connect() as con:
            rows = con.execute(
                "SELECT * FROM claims WHERE claimant_id=? AND loss_date>=? ORDER BY loss_date DESC, claim_id",
                (claimant_id, since),
            ).fetchall()
            return [self._claim_from_row(con, r) for r in rows]

    def similar_pool(self, claim: ClaimRecord) -> list[ClaimRecord]:
        """Claims (other than this one) with the same claimant or a shared vendor."""
        vendors = sorted(claim.vendors)
        marks = ",".join("?" * len(vendors)) or "NULL"
        sql = (
            "SELECT DISTINCT c.* FROM claims c LEFT JOIN line_items li ON li.claim_id=c.claim_id "
            f"WHERE c.claim_id<>? AND (c.claimant_id=? OR li.vendor IN ({marks})) ORDER BY c.claim_id"
        )
        with self.connect() as con:
            rows = con.execute(sql, (claim.claim_id, claim.claimant_id, *vendors)).fetchall()
            return [self._claim_from_row(con, r) for r in rows]

    def update_queue(self, claim_id: str, queue_id: str, audit_row: dict | None = None) -> None:
        """Change the queue and write its audit entry in one transaction."""
        with self.connect() as con:
            con.execute("UPDATE claims SET queue_id=?, status='routed' WHERE claim_id=?", (queue_id, claim_id))
            if audit_row:
                self._insert_audit(con, audit_row)

    def add_note(self, note: NoteRecord, audit_row: dict | None = None) -> None:
        """Insert the note and its audit entry in one transaction."""
        with self.connect() as con:
            con.execute(
                "INSERT INTO notes VALUES (?,?,?,?,?,?)",
                (note.note_id, note.claim_id, note.author_id, note.created_at, note.text, note.idempotency_key),
            )
            if audit_row:
                self._insert_audit(con, audit_row)

    def find_note(self, claim_id: str, idempotency_key: str) -> NoteRecord | None:
        with self.connect() as con:
            r = con.execute(
                "SELECT * FROM notes WHERE claim_id=? AND idempotency_key=?", (claim_id, idempotency_key)
            ).fetchone()
            return NoteRecord(**dict(r)) if r else None

    def notes_for_claim(self, claim_id: str) -> list[NoteRecord]:
        with self.connect() as con:
            return [NoteRecord(**dict(r)) for r in con.execute("SELECT * FROM notes WHERE claim_id=?", (claim_id,))]

    # ---------- policies ----------
    def get_policy(self, policy_number: str) -> PolicyRecord | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM policies WHERE policy_number=?", (policy_number,)).fetchone()
        if not r:
            return None
        return PolicyRecord(
            policy_number=r["policy_number"], insured=r["insured"], lob=r["lob"],
            effective_from=r["effective_from"], effective_to=r["effective_to"],
            coverages=tuple(CoverageRecord(**c) for c in json.loads(r["coverages"])),
            exclusions=tuple(json.loads(r["exclusions"])),
        )

    # ---------- documents ----------
    def get_document(self, document_id: str) -> DocumentRecord | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM documents WHERE document_id=?", (document_id,)).fetchone()
            return DocumentRecord(r["document_id"], r["claim_id"], r["file_name"], bytes(r["content"])) if r else None

    # ---------- catalogues ----------
    def queues(self) -> list[QueueRecord]:
        with self.connect() as con:
            return [
                QueueRecord(r["queue_id"], r["name"], r["lob"], tuple(json.loads(r["routing_rules"])))
                for r in con.execute("SELECT * FROM queues ORDER BY queue_id")
            ]

    def fraud_indicators(self) -> list[FraudIndicatorRecord]:
        with self.connect() as con:
            return [
                FraudIndicatorRecord(r["indicator_id"], r["name"], r["description"], r["severity"])
                for r in con.execute("SELECT * FROM fraud_indicators ORDER BY indicator_id")
            ]

    # ---------- confirm tokens ----------
    def insert_token(self, t: TokenRecord) -> None:
        with self.connect() as con:
            con.execute(
                "INSERT INTO confirm_tokens VALUES (?,?,?,?,?,?,?,?)",
                (t.token_hash, t.user_id, t.tool, t.args_hash, t.issued_at, t.expires_at, t.used_at, t.revoked_at),
            )

    def get_token(self, token_hash: str) -> TokenRecord | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM confirm_tokens WHERE token_hash=?", (token_hash,)).fetchone()
            return TokenRecord(**dict(r)) if r else None

    def mark_token_used(self, token_hash: str, at: str) -> bool:
        with self.connect() as con:
            cur = con.execute(
                "UPDATE confirm_tokens SET used_at=? WHERE token_hash=? AND used_at IS NULL AND revoked_at IS NULL",
                (at, token_hash),
            )
            return cur.rowcount == 1

    def revoke_token(self, token_hash: str, at: str) -> None:
        with self.connect() as con:
            con.execute(
                "UPDATE confirm_tokens SET revoked_at=? WHERE token_hash=? AND used_at IS NULL AND revoked_at IS NULL",
                (at, token_hash),
            )

    def purge_tokens(self, before: str) -> int:
        with self.connect() as con:
            return con.execute("DELETE FROM confirm_tokens WHERE expires_at<?", (before,)).rowcount

    # ---------- audit ----------
    @staticmethod
    def _insert_audit(con: sqlite3.Connection, row: dict) -> None:
        cols = ",".join(row)
        con.execute(f"INSERT INTO audit ({cols}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))

    def insert_audit(self, row: dict) -> None:
        with self.connect() as con:
            self._insert_audit(con, row)

    def audit_rows(self, claim_id: str | None = None) -> list[dict]:
        with self.connect() as con:
            if claim_id:
                rows = con.execute("SELECT * FROM audit WHERE claim_id=? ORDER BY seq", (claim_id,))
            else:
                rows = con.execute("SELECT * FROM audit ORDER BY seq")
            return [dict(r) for r in rows]

    def purge_audit(self, before: str) -> int:
        with self.connect() as con:
            return con.execute("DELETE FROM audit WHERE created_at<?", (before,)).rowcount
