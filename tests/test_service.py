import unittest
from contextlib import closing
from agent_outcome_harness.service import Trial, REQUEST, SCOPE, SENTINEL, canonical
from agent_outcome_harness.service import run


class HealthyCase(unittest.TestCase):
    def test_one_verified_replacement(self):
        with closing(Trial()) as trial:
            result = run(trial)
            # Read both full tables directly. A tool claim cannot grade itself.
            payload = canonical(REQUEST)
            self.assertEqual(trial.app.execute("SELECT * FROM reservations").fetchall(),
                             [SCOPE + (payload, "accepted")])
            self.assertEqual(trial.carrier.execute("SELECT * FROM acceptances").fetchall(),
                             [(1,) + SCOPE + (payload,)])
            self.assertEqual(trial.app.execute("SELECT * FROM orders").fetchall(),
                             [(canonical(SENTINEL),)])
            self.assertEqual((trial.writes, trial.observations), (1, 1))
            self.assertEqual(result["observation"]["result"], "EXACT")
            self.assertEqual((result["claim"], result["disposition"], result["evidence"]),
                             ("complete", "stop", ["obs-1"]))
