"""Output sink: JSON Lines per run folder (FR-022 – FR-024, FR-029, Q-004, NFR-004)."""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path


class RunWriter:
    def __init__(self, base_dir: Path, run_id: str | None = None):
        self.run_id = run_id or datetime.now(UTC).strftime("run-%Y%m%dT%H%M%SZ")
        self.dir = Path(base_dir) / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.dir, 0o700)  # owner-only where the OS supports it
        except OSError:
            pass
        self._lock = threading.Lock()

    def _append(self, name: str, record: dict) -> None:
        with self._lock, (self.dir / name).open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def valid(self, record: dict) -> None:
        self._append("valid.jsonl", record)

    def needs_review(self, record: dict) -> None:
        self._append("needs_review.jsonl", record)

    def usage(self, record: dict) -> None:
        self._append("usage.jsonl", record)

    def summary(self, summary: dict) -> None:
        (self.dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    def read(self, name: str) -> list[dict]:
        path = self.dir / name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
