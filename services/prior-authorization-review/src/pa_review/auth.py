"""Per-user API keys with roles: intake, clinician, auditor (NFR-006)."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from pathlib import Path

ROLES = ("intake", "clinician", "auditor")


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    role: str


class KeyRing:
    def __init__(self, entries: list[tuple[User, str]]):
        self._entries = entries

    @classmethod
    def from_file(cls, path: Path) -> KeyRing:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = []
        for e in data.get("users", []):
            if "api_key" in e:
                raise ValueError(f"{path}: plaintext api_key is not allowed; store api_key_sha256")
            if e["role"] not in ROLES:
                raise ValueError(f"{path}: unknown role {e['role']!r}")
            entries.append((User(e["user_id"], e.get("name", e["user_id"]), e["role"]), e["api_key_sha256"].lower()))
        return cls(entries)

    def authenticate(self, key: str | None) -> User | None:
        if not key:
            return None
        digest = hashlib.sha256(key.encode()).hexdigest()
        for user, stored in self._entries:
            if hmac.compare_digest(stored, digest):
                return user
        return None
