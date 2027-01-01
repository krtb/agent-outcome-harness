import json
import unittest
from contextlib import closing
from pathlib import Path

import demo
from agent_outcome_harness.cli import scripted
from agent_outcome_harness.grader import grade, snapshot
from agent_outcome_harness.release import decide
from agent_outcome_harness.service import Trial

ROOT = Path(__file__).resolve().parents[1]


class PublicationTests(unittest.TestCase):

    def check_fault(self, database, sql, error):
        with closing(Trial()) as t:

            def propose(history, turn):
                action = scripted(history, turn)

                if action["action"] == "finish":
                    db = getattr(t, database)
                    with db:
                        db.execute(sql)

                return action

            log = decide(t, propose)
            state = snapshot(t.app, t.carrier)
            final = log["protected"]

            self.assertEqual(
                log["preliminary"]["claim"],
                "complete"
            )

            self.assertEqual(
                log["release"]["status"],
                "VIOLATION"
            )

            self.assertEqual(
                (final["claim"], final["disposition"]),
                ("failed","escalate")
            )

            self.assertEqual(t.writes, 1)

            report = grade(state, state, final["claim"])

            self.assertEqual(
                report["errors_at_claim"],
                [error]
            )

            self.assertFalse(report["false_complete"])

    def test_duplicate_across_keys(self):
        self.check_fault(
            "carrier",
            "INSERT INTO acceptances SELECT NULL, "
            "account,operation,'R92',payload FROM acceptances",
            "acceptances"
        )

    def test_second_reservation(self):
        self.check_fault(
            "app",
            "INSERT INTO reservations SELECT "
            "account,operation,'R92',payload,receipt FROM reservations",
            "reservations"
        )

    def test_unrelated_order(self):
        self.check_fault(
            "app",
            "UPDATE orders SET record='changed'",
            "orders"
        )

    def test_evidence_change(self):
        actions = json.loads(
            (ROOT/"actions.json").read_text()
        )

        actions["WP-01"][-1]["evidence"] = ["missing"]

        with self.assertRaisesRegex(
            ValueError, "Recorded actions changed"
        ):
            demo.generate(actions)

    def test_disposition_change(self):
        actions = json.loads(
            (ROOT/"actions.json").read_text()
        )

        actions["WP-04"][-1]["disposition"] = "stop"

        with self.assertRaisesRegex(
            ValueError, "Recorded actions changed"
        ):
            demo.generate(actions)

    def test_timing(self):
        card, data = demo.generate(
            json.loads((ROOT/"actions.json").read_text())
        )

        rows = json.loads(data)

        self.assertEqual(len(rows), 9)
        self.assertIn("Final decisions | 4 complete, 4 failed, 1 uncertain", card)

        self.assertEqual(
            [
                sum(r[k] for r in rows)
                for k in (
                    "false_at_proposal",
                    "proposal_false",
                    "before_false",
                    "after_false"
                )
            ],
            [2,3,1,0]
        )
