"""Use cases: check permission, apply the rules, save in one transaction."""

import hashlib
import sqlite3
from collections.abc import Callable
from datetime import datetime

from .domain import Conflict, InvalidInput, Job, NotFound, Role, Status, User, initial_status, require_role
from .repository import Repository


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class JobService:
    def __init__(self, connection: sqlite3.Connection, now: Callable[[], datetime]) -> None:
        self._db = connection
        self._jobs = Repository(connection)
        self._now = now

    def authenticate(self, token: str) -> User | None:
        return self._jobs.user_for_session(hash_token(token), self._now())

    def create(self, user: User, description: object, cost_pence: object, is_emergency: object) -> Job:
        require_role(user, Role.COORDINATOR)
        if not isinstance(description, str) or not description.strip():
            raise InvalidInput("Enter a description.")
        # bool is a kind of int in Python, so it has to be excluded by name.
        if not isinstance(cost_pence, int) or isinstance(cost_pence, bool) or cost_pence < 0:
            raise InvalidInput("Enter the cost in whole pence, zero or more.")
        if not isinstance(is_emergency, bool):
            raise InvalidInput("Say whether this is an emergency.")
        with self._db:
            status = initial_status(cost_pence, is_emergency)
            return self._jobs.add_job(description.strip(), cost_pence, is_emergency, status)

    def list_jobs(self, user: User) -> list[Job]:
        return self._jobs.jobs()

    def list_for_review(self, user: User) -> list[Job]:
        require_role(user, Role.OPERATIONS_DIRECTOR)
        return self._jobs.emergencies_over_limit()

    def start(self, user: User, job_id: int) -> Job:
        require_role(user, Role.COORDINATOR)
        with self._db:
            self._move(job_id, Status.READY, Status.STARTED)
        return self._get(job_id)

    def approve(self, user: User, job_id: int) -> Job:
        return self._decide(user, job_id, "approved", None, Status.READY)

    def refuse(self, user: User, job_id: int, reason: object) -> Job:
        require_role(user, Role.OPERATIONS_DIRECTOR)
        if not isinstance(reason, str) or not reason.strip():
            raise InvalidInput("Enter a reason for refusing the job.")
        return self._decide(user, job_id, "refused", reason.strip(), Status.REFUSED)

    def _decide(self, user: User, job_id: int, decision: str, reason: str | None, new: Status) -> Job:
        require_role(user, Role.OPERATIONS_DIRECTOR)
        with self._db:  # the status and the record of who decided are saved together
            self._move(job_id, Status.AWAITING_APPROVAL, new)
            self._jobs.add_decision(job_id, decision, reason, user.id, self._now())
        return self._get(job_id)

    def _move(self, job_id: int, expected: Status, new: Status) -> None:
        if not self._jobs.change_status(job_id, expected, new):
            current = self._get(job_id).status.replace("_", " ")
            raise Conflict(f"This job is {current}, so that isn't possible.")

    def _get(self, job_id: int) -> Job:
        job = self._jobs.job(job_id)
        if job is None:
            raise NotFound("Job not found.")
        return job
