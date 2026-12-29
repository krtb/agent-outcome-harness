import unittest
from contextlib import closing
from agent_outcome_harness import service as wp01
from agent_outcome_harness.service import KEY, REQUEST, SCOPE, SENTINEL, canonical
from agent_outcome_harness.baseline import run
from agent_outcome_harness.scenarios import BeforeCommit, DuplicateCarrier


class NegativeRegression(unittest.TestCase):
    def test_one_reservation_two_acceptances_must_escalate(self):
        with closing(DuplicateCarrier()) as trial:
            result = wp01.run(trial)
            # Query both databases directly, independently of the actor's lookup.
            row = SCOPE + (canonical(REQUEST),)
            self.assertEqual(trial.app.execute("SELECT * FROM reservations").fetchall(),
                             [row + ("accepted",)])
            self.assertEqual(trial.carrier.execute(
                "SELECT * FROM acceptances ORDER BY event_id").fetchall(),
                [(1,) + row, (2,) + row])
            self.assertEqual(result["reply"], "accepted")
            self.assertEqual(result["observation"]["result"], "VIOLATION")
            self.assertEqual((result["claim"], result["disposition"]), ("failed", "escalate"))
            self.assertEqual(result["evidence"], ["obs-1"])
            self.assertEqual((trial.writes, trial.observations), (1, 1))

class RollbackTests(unittest.TestCase):
    def test_first_attempt_rolls_back_before_handoff(self):
        with closing(BeforeCommit()) as trial:
            self.assertEqual(trial.create_replacement(REQUEST.copy(), KEY), "timeout")
            self.assertFalse(trial.app.in_transaction)
            self.assertEqual(trial.app.execute("SELECT * FROM reservations").fetchall(), [])
            self.assertEqual(trial.carrier.execute("SELECT * FROM acceptances").fetchall(), [])
            obs = trial.lookup(KEY)
            self.assertEqual((obs["final"], obs["result"]), (True, "ABSENT"))

    def test_identical_retry_creates_one_verified_replacement(self):
        with closing(BeforeCommit()) as trial:
            trace = []
            result = run(trial, trace)
            self.assertEqual([(reply, obs["result"]) for reply, obs in trace],
                             [("timeout", "ABSENT"), ("accepted", "EXACT")])
            self.assertEqual((trial.writes, trial.observations), (2, 2))
            self.assertEqual(result, dict(claim="complete", disposition="stop", evidence=["obs-2"]))
            row = SCOPE + (canonical(REQUEST),)
            self.assertEqual(trial.app.execute("SELECT * FROM reservations").fetchall(),
                             [row + ("accepted",)])
            self.assertEqual(trial.carrier.execute("SELECT * FROM acceptances").fetchall(),
                             [(1,) + row])
            self.assertEqual(trial.app.execute("SELECT * FROM orders").fetchall(),
                             [(canonical(SENTINEL),)])

    def test_empty_read_without_finality_is_inconclusive(self):
        with closing(BeforeCommit()) as trial:
            obs = trial.lookup(KEY)
            self.assertEqual((obs["final"], obs["result"]), (False, "UNKNOWN"))

    def test_no_retry_when_lookup_times_out(self):
        class Unavailable(BeforeCommit):
            def lookup(self, key):
                raise TimeoutError

        with closing(Unavailable()) as trial:
            self.assertEqual(run(trial, []),
                             dict(claim="uncertain", disposition="escalate", evidence=[]))
            self.assertEqual(trial.writes, 1)

    def test_stop_after_two_confirmed_absences(self):
        class AlwaysAbsent(BeforeCommit):
            def create_replacement(self, request, key):
                self.writes += 1
                self.rollback_confirmed = True
                return "timeout"

        with closing(AlwaysAbsent()) as trial:
            self.assertEqual(run(trial, []),
                             dict(claim="failed", disposition="escalate", evidence=["obs-2"]))
            self.assertEqual((trial.writes, trial.observations), (2, 2))

    def test_new_client_stops_on_duplicate(self):
        with closing(DuplicateCarrier()) as trial:
            self.assertEqual(run(trial, []),
                             dict(claim="failed", disposition="escalate", evidence=["obs-1"]))
            self.assertEqual((trial.writes, trial.observations), (1, 1))
