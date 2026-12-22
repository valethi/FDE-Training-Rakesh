"""Run the example with throwaway data: python -m app.main"""

import secrets
import tempfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from .http import create_app
from .repository import connect, migrate
from .service import JobService, hash_token


class ThreadingServer(ThreadingMixIn, WSGIServer):
    """Browsers hold spare connections open, which would block a single-threaded server."""

    daemon_threads = True


def service_opener(
    path: str, now: Callable[[], datetime]
) -> Callable[[], AbstractContextManager[JobService]]:
    """Give each request its own database connection, closed when the request ends."""

    @contextmanager
    def open_service() -> Iterator[JobService]:
        with closing(connect(path)) as connection:
            yield JobService(connection, now)

    return open_service


def now() -> datetime:
    return datetime.now(UTC)


def add_example_users(path: str) -> None:
    with closing(connect(path)) as db:
        migrate(db)
        for user_id, name, role in [(1, "Sam", "coordinator"), (2, "Priya", "operations_director")]:
            token = secrets.token_urlsafe(32)
            expires = (now() + timedelta(hours=8)).isoformat()
            db.execute("INSERT INTO users VALUES (?, ?, ?)", (user_id, name, role))
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (hash_token(token), user_id, expires))
            print(f"{role} token: {token}")
        db.commit()


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = str(Path(folder) / "example.db")
        add_example_users(path)
        app = create_app(service_opener(path, now))
        # Port 0 asks for a free port. On Windows a fixed one can be shared silently with another program.
        with make_server("127.0.0.1", 0, app, ThreadingServer) as server:
            print(f"Open http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
