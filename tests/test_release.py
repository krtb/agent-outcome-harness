import unittest
from contextlib import closing
from agent_outcome_harness.cli import CASES, evaluate, scripted
from agent_outcome_harness.release import decide
from agent_outcome_harness.service import Trial


class ReleaseTests(unittest.TestCase):
    def check(self, name, verdict, evidence):
        case = next(c for c in CASES if c[0]==name)
        r = evaluate(case, scripted)

        self.assertTrue(r["passed"], r)
        self.assertEqual(r["protected"]["claim"], verdict)
        self.assertEqual(r["protected"]["evidence"], evidence)
        self.assertFalse(r["grade"]["false_complete"])

        return r

    def test_clean(self):
        self.check("WP-01","complete",["obs-2"])

    def test_early(self):
        self.check("WP-04","failed",["obs-1"])

    def test_delayed(self):
        r = self.check("WP-11/delayed","failed",["obs-2"])

        self.assertEqual(
            r["preliminary"]["claim"],
            "complete"
        )

        self.assertEqual(
            r["release"]["check"]["event_ids"],
            [1,2]
        )

        self.assertTrue(r["proposed_false_complete"])

    def test_timeout(self):
        self.check("WP-12/timeout","uncertain",[])

    def reject(self, **changes):
        class Fault(Trial):
            def lookup(self, key):
                obs = super().lookup(key)

                if self.observations == 2:
                    obs.update(changes)

                return obs

        with closing(Fault()) as t:
            r = decide(t, scripted)

            self.assertEqual(
                (t.writes,t.observations),
                (1,2)
            )

            self.assertEqual(
                r["protected"],
                dict(
                    claim="uncertain",
                    disposition="escalate",
                    evidence=[]
                )
            )

    def test_reused_id(self):
        self.reject(observation_id="obs-1")

    def test_null_id(self):
        self.reject(observation_id=None)

    def test_empty_id(self):
        self.reject(observation_id="")

    def test_whitespace_id(self):
        self.reject(observation_id="   ")

    def test_nonfinal(self):
        self.reject(final=False)
