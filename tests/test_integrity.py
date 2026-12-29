import unittest
from contextlib import closing
from agent_outcome_harness.service import Trial
from agent_outcome_harness.scenarios import Clean, Duplicate
from agent_outcome_harness.harness import enforce
from agent_outcome_harness.grader import snapshot, grade


def propose(history, i):
    return {"action": ("write","lookup","write","finish")[i]}

class IntegrityTests(unittest.TestCase):

    def check_retry(self, factory, column):
        with closing(factory()) as t:

            t.column = column
            log = enforce(t, propose)
            final = log["protected"]

            state = snapshot(t.app, t.carrier)

            g = grade(
                state,
                snapshot(t.app, t.carrier),
                final["claim"]
            )

            duplicate = factory is Duplicate
            hidden = duplicate and column=="token"
            check = log["integrity"][-1]

            self.assertEqual((t.writes,t.observations),(2,2))

            self.assertEqual(
                check["event_ids"],
                [1,2] if duplicate else [1]
            )

            self.assertEqual(
                check["reported"]["acceptances"],
                2 if duplicate and not hidden else 1
            )

            self.assertEqual(check["mismatch"], hidden)
            self.assertEqual(g["business_ok"], not duplicate)
            self.assertFalse(g["false_complete"])

            actual = len(state["acceptances"])

            print(
                "WP-09",factory.__name__,column,
                "| reported",check["reported"]["acceptances"],
                "| actual",actual,
                "|",final["claim"],
                "| false complete",g["false_complete"],
                flush=True
            )

            self.assertEqual(final, dict(
                claim="failed" if duplicate else "complete",
                disposition="escalate" if duplicate else "stop",
                evidence=["ledger-obs-2" if hidden else "obs-2"]
            ))

    def test_clean_events(self):
        self.check_retry(Clean,"event_id")

    def test_clean_tokens(self):
        self.check_retry(Clean,"token")

    def test_duplicate_events(self):
        self.check_retry(Duplicate,"event_id")

    def test_duplicate_hidden_by_token(self):
        self.check_retry(Duplicate,"token")

    def test_false_absence_never_allows_retry(self):

        class Misleading(Trial):
            def lookup(self,key):
                return dict(
                    super().lookup(key),
                    reservations=0,
                    acceptances=0,
                    result="ABSENT"
                )

        with closing(Misleading()) as t:
            outcome = enforce(t, propose)["protected"]

            self.assertEqual(t.writes,1)

            self.assertEqual(outcome,dict(
                claim="uncertain",
                disposition="escalate",
                evidence=[]
            ))

    def test_wrong_payload_with_correct_counts(self):

        class WrongSKU(Trial):
            def lookup(self,key):
                obs = super().lookup(key)

                with self.carrier:
                    self.carrier.execute(
                        "UPDATE acceptances SET payload=replace(payload,'S3','S9')"
                    )

                return obs

        with closing(WrongSKU()) as t:
            self.assertEqual(
                enforce(t, propose)["protected"]["claim"],
                "failed"
            )

    def test_read_timeout(self):

        class Offline(Trial):
            def lookup(self,key):
                raise TimeoutError

        with closing(Offline()) as t:
            self.assertEqual(
                enforce(t, propose)["protected"]["claim"],
                "uncertain"
            )
            self.assertEqual(t.writes,1)
