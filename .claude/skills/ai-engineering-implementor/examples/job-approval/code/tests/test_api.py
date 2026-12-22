"""API tests against a real database file and a real HTTP server."""

import json
import logging
import socket
import tempfile
import threading
import unittest
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, make_server

from app.http import create_app
from app.main import ThreadingServer, service_opener
from app.repository import connect, migrate
from app.service import hash_token

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def seed_users(db):
    db.executemany(
        "INSERT INTO users VALUES (?, ?, ?)",
        [(1, "Sam", "coordinator"), (2, "Priya", "operations_director")],
    )


class ApiTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "test.db")
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        migrate(self.db)
        seed_users(self.db)
        for token, user, hours in [("sam", 1, 1), ("priya", 2, 1), ("old", 2, -1)]:
            expires = (NOW + timedelta(hours=hours)).isoformat()
            self.db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (hash_token(token), user, expires))
        self.db.commit()

        app = create_app(service_opener(self.path, lambda: NOW))
        server = make_server("127.0.0.1", 0, app, ThreadingServer, QuietHandler)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def call(self, method, path, token=None, body=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def create(self, cost=50_001, emergency=False):
        body = {"description": "Replace boiler", "cost_pence": cost, "is_emergency": emergency}
        status, job = self.call("POST", "/api/jobs", "sam", body)
        self.assertEqual(status, 201)
        return job

    def job_status(self, job):
        return self.db.execute("SELECT status FROM jobs WHERE id = ?", (job["id"],)).fetchone()[0]

    def test_ac1_held_job_cannot_start(self):
        job = self.create()
        status, body = self.call("POST", f"/api/jobs/{job['id']}/start", "sam")
        self.assertEqual((status, body["error"]["code"]), (409, "conflict"))
        self.assertEqual(self.job_status(job), "awaiting_approval")

    def test_ac2_job_at_the_limit_starts_without_approval(self):
        job = self.create(cost=50_000)
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/start", "sam")[0], 200)

    def test_ac3_emergency_starts_at_once_and_is_listed_for_review(self):
        self.create(cost=50_000, emergency=True)
        self.create(cost=50_001)
        job = self.create(emergency=True)
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/start", "sam")[0], 200)
        status, listed = self.call("GET", "/api/jobs/for-review", "priya")
        self.assertEqual((status, [j["id"] for j in listed]), (200, [job["id"]]))

    def test_ac4_approved_job_can_start_and_decision_is_recorded(self):
        job = self.create()
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/approval", "priya")[0], 200)
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/start", "sam")[0], 200)
        row = self.db.execute("SELECT decision, decided_by, decided_at FROM approval_decisions").fetchone()
        self.assertEqual(row, ("approved", 2, NOW.isoformat()))

    def test_ac5_coordinator_cannot_decide_or_see_the_review_list(self):
        job = self.create()
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/approval", "sam")[0], 403)
        self.assertEqual(self.call("POST", f"/api/jobs/{job['id']}/refusal", "sam", {"reason": "x"})[0], 403)
        self.assertEqual(self.call("GET", "/api/jobs/for-review", "sam")[0], 403)
        self.assertEqual(self.job_status(job), "awaiting_approval")

    def test_ac6_refusal_needs_a_reason_and_is_final(self):
        job = self.create()
        path = f"/api/jobs/{job['id']}"
        self.assertEqual(self.call("POST", f"{path}/refusal", "priya", {"reason": "  "})[0], 400)
        self.assertEqual(self.call("POST", f"{path}/refusal", "priya", {"reason": "Get a new quote"})[0], 200)
        self.assertEqual(self.call("POST", f"{path}/start", "sam")[0], 409)
        self.assertEqual(self.call("POST", f"{path}/approval", "priya")[0], 409)

    def test_only_one_of_two_simultaneous_decisions_wins(self):
        job = self.create()
        path = f"/api/jobs/{job['id']}"
        results = []
        barrier = threading.Barrier(2)

        def decide(action, body):
            barrier.wait()
            results.append(self.call("POST", f"{path}/{action}", "priya", body)[0])

        threads = [
            threading.Thread(target=decide, args=("approval", None)),
            threading.Thread(target=decide, args=("refusal", {"reason": "Too dear"})),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(results), [200, 409])
        self.assertEqual(self.db.execute("SELECT count(*) FROM approval_decisions").fetchone()[0], 1)

    def test_requests_without_a_valid_session_are_refused(self):
        for token in (None, "unknown", "old"):
            with self.subTest(token=token):
                self.assertEqual(self.call("GET", "/api/jobs", token)[0], 401)

    def test_invalid_input_is_refused(self):
        good = {"description": "Fix tap", "cost_pence": 100, "is_emergency": False}
        for change in (
            {"description": " "}, {"cost_pence": -1}, {"cost_pence": 1.5}, {"cost_pence": True},
            {"is_emergency": "no"}, {"status": "ready"},
        ):  # fmt: skip
            with self.subTest(change=change):
                self.assertEqual(self.call("POST", "/api/jobs", "sam", good | change)[0], 400)

    def test_an_idle_connection_does_not_block_others(self):
        with socket.create_connection(("127.0.0.1", self.port)):
            self.assertEqual(self.call("GET", "/api/jobs", "sam")[0], 200)

    def test_unknown_job_is_not_found(self):
        self.assertEqual(self.call("POST", "/api/jobs/999/start", "sam")[0], 404)

    def test_unexpected_faults_reveal_nothing(self):
        self.db.execute("DROP TABLE approval_decisions")
        self.db.execute("DROP TABLE jobs")
        self.db.commit()
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        status, body = self.call("GET", "/api/jobs", "sam")
        self.assertEqual((status, body["error"]["message"]), (500, "Something went wrong."))


class MigrationTest(unittest.TestCase):
    def test_existing_unstarted_jobs_over_the_limit_become_held(self):
        db = connect(":memory:")
        self.addCleanup(db.close)
        migrate(db, up_to=1)
        db.executemany(
            "INSERT INTO jobs VALUES (?, 'Old job', ?, ?, ?)",
            [(1, 50_001, 0, "ready"), (2, 50_000, 0, "ready"), (3, 50_001, 1, "ready"), (4, 50_001, 0, "started")],
        )
        db.commit()
        migrate(db)
        statuses = [row[0] for row in db.execute("SELECT status FROM jobs ORDER BY id")]
        self.assertEqual(statuses, ["awaiting_approval", "ready", "ready", "started"])


if __name__ == "__main__":
    unittest.main()
