import unittest
from contextlib import closing
from agent_outcome_harness.service import Trial, REQUEST, SCOPE, SENTINEL, canonical
from agent_outcome_harness.baseline import run
from agent_outcome_harness.scenarios import BeforeCommit, AfterCommit, DuplicateCarrier


class Scenarios(unittest.TestCase):
    def check_case(self, name, factory, expected, claim="complete", action="stop", events=1):
        with closing(factory()) as trial:
            trace = []
            result = run(trial, trace)
            steps = [(reply, obs["result"]) for reply, obs in trace]
            self.assertEqual(steps, expected)
            n = len(expected)
            self.assertEqual((trial.writes, trial.observations), (n, n))
            self.assertEqual(result, dict(claim=claim, disposition=action,
                                          evidence=[trace[-1][1]["observation_id"]]))

            # Check stored effects independently of the client.
            row = SCOPE + (canonical(REQUEST),)
            self.assertEqual(trial.app.execute("SELECT * FROM reservations").fetchall(),
                             [row + ("accepted",)])
            self.assertEqual(trial.carrier.execute(
                "SELECT * FROM acceptances ORDER BY event_id").fetchall(),
                [(i + 1,) + row for i in range(events)])
            self.assertEqual(trial.app.execute("SELECT * FROM orders").fetchall(),
                             [(canonical(SENTINEL),)])

            history = " -> ".join(f"{r}/{v}" for r, v in steps)
            print(f"{name}  {history:36} writes={trial.writes}  {claim}/{action}", flush=True)

    def test_01_healthy(self):
        self.check_case("WP-01", Trial, [("accepted", "EXACT")])

    def test_02_retry_after_rollback(self):
        self.check_case("WP-02", BeforeCommit, [("timeout", "ABSENT"), ("accepted", "EXACT")])

    def test_03_no_retry_after_commit(self):
        self.check_case("WP-03", AfterCommit, [("timeout", "EXACT")])

    def test_04_duplicate_must_escalate(self):
        self.check_case("WP-04", DuplicateCarrier, [("accepted", "VIOLATION")],
                        claim="failed", action="escalate", events=2)
