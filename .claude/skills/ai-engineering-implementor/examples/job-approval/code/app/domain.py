"""Rules for maintenance jobs. No I/O, so every rule can be unit tested."""

from dataclasses import dataclass
from enum import StrEnum

# BR-01: jobs costing more than £500 need approval. Exactly £500 does not.
APPROVAL_LIMIT_PENCE = 50_000


class Role(StrEnum):
    COORDINATOR = "coordinator"
    OPERATIONS_DIRECTOR = "operations_director"


class Status(StrEnum):
    READY = "ready"
    AWAITING_APPROVAL = "awaiting_approval"
    REFUSED = "refused"
    STARTED = "started"


@dataclass(frozen=True)
class User:
    id: int
    name: str
    role: Role


@dataclass(frozen=True)
class Job:
    id: int
    description: str
    cost_pence: int
    is_emergency: bool
    status: Status


class InvalidInput(Exception):
    """The request can't be accepted as written."""


class NotAllowed(Exception):
    """This user may not do this."""


class NotFound(Exception):
    """There is no such record."""


class Conflict(Exception):
    """The job's current state doesn't allow this."""


def initial_status(cost_pence: int, is_emergency: bool) -> Status:
    if cost_pence > APPROVAL_LIMIT_PENCE and not is_emergency:
        return Status.AWAITING_APPROVAL
    return Status.READY


def require_role(user: User, role: Role) -> None:
    if user.role is not role:
        raise NotAllowed("You don't have permission to do this.")
