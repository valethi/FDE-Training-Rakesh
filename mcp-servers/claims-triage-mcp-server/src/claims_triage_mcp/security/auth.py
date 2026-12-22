"""API-Key Auth (FR-032, FR-032a, FR-033, FR-037, AD-007).

Keys are stored only as SHA-256 hashes. `AuthProvider` is the seam where OAuth 2.1 can replace
API keys later without changing tool code.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

Role = Literal["adjuster", "senior_adjuster", "read_only"]
ROLES: tuple[str, ...] = ("adjuster", "senior_adjuster", "read_only")
LOBS: tuple[str, ...] = ("property", "liability", "marine")
WRITE_ROLES = frozenset({"adjuster", "senior_adjuster"})


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    role: Role
    lobs: frozenset[str]

    @property
    def can_write(self) -> bool:
        return self.role in WRITE_ROLES


def hash_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


class AuthProvider(Protocol):
    def authenticate(self, api_key: str | None) -> User | None: ...
    def get_user(self, user_id: str) -> User | None: ...


class ApiKeyAuthProvider:
    """Validates per-user API keys against a file of SHA-256 hashes."""

    def __init__(self, users: list[tuple[User, str]]):
        self._by_hash = {h: u for u, h in users}
        self._by_id = {u.user_id: u for u, _ in users}

    @classmethod
    def from_file(cls, path: Path) -> ApiKeyAuthProvider:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        users: list[tuple[User, str]] = []
        for entry in data.get("users", []):
            if "api_key" in entry:
                raise ValueError(f"{path}: plaintext 'api_key' is not allowed; store 'api_key_sha256' only")
            role = entry["role"]
            lobs = frozenset(entry["lobs"])
            if role not in ROLES or not lobs or not lobs <= set(LOBS):
                raise ValueError(f"{path}: invalid role or lobs for user {entry.get('user_id')!r}")
            digest = entry["api_key_sha256"].lower()
            if len(digest) != 64:
                raise ValueError(f"{path}: api_key_sha256 for {entry['user_id']!r} is not a SHA-256 hex digest")
            users.append((User(entry["user_id"], entry.get("name", entry["user_id"]), role, lobs), digest))
        return cls(users)

    def authenticate(self, api_key: str | None) -> User | None:
        if not api_key:
            return None
        digest = hash_key(api_key)
        for stored, user in self._by_hash.items():
            if hmac.compare_digest(stored, digest):
                return user
        return None

    def get_user(self, user_id: str) -> User | None:
        return self._by_id.get(user_id)
