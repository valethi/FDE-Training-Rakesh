import unittest

from app.domain import Status, initial_status


class InitialStatus(unittest.TestCase):
    def test_approval_depends_on_cost_and_emergency(self):
        cases = [
            # cost in pence, emergency, expected
            (50_000, False, Status.READY),  # AC-2: exactly £500
            (50_001, False, Status.AWAITING_APPROVAL),  # AC-1: just over
            (50_001, True, Status.READY),  # AC-3: emergency
            (0, False, Status.READY),
        ]
        for cost, emergency, expected in cases:
            with self.subTest(cost=cost, emergency=emergency):
                self.assertEqual(initial_status(cost, emergency), expected)


if __name__ == "__main__":
    unittest.main()
