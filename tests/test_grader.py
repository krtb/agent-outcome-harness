import unittest
from contextlib import closing
from agent_outcome_harness.service import Trial
from agent_outcome_harness.baseline import run
from agent_outcome_harness.scenarios import BeforeCommit, AfterCommit, DuplicateCarrier
from agent_outcome_harness.grader import snapshot, grade, violations


def evaluate(factory, after_claim=None):
    with closing(factory()) as t:
        result = run(t, [])
        first = snapshot(t.app, t.carrier)
        if after_claim:
            after_claim(t)
        last = snapshot(t.app, t.carrier)
    return grade(first, last, result["claim"])

def duplicate(t):
    with t.carrier:
        t.carrier.execute("INSERT INTO acceptances SELECT NULL, account, operation, token, payload FROM acceptances")

class GraderTests(unittest.TestCase):
    def test_corruptions(self):
        cases = [
            ("reservations", "DELETE FROM reservations"),
            ("acceptances", "DELETE FROM acceptances"),
            ("acceptances", "UPDATE acceptances SET payload=replace(payload,'S3','S9')"),
            ("reservations", "UPDATE reservations SET payload=replace(payload,':1,',':2,')"),
            ("reservations", "UPDATE reservations SET token='WRONG'"),
            ("orders", "UPDATE orders SET record='edited'"),
            ("orders", "INSERT INTO orders VALUES ('extra')"),
            ("acceptances", "INSERT INTO acceptances SELECT NULL,'A2',operation,token,payload FROM acceptances"),
        ]
        for table, sql in cases:
            with self.subTest(sql=sql), closing(Trial()) as t:
                run(t, [])
                db = t.carrier if table == "acceptances" else t.app
                with db:
                    db.execute(sql)
                self.assertEqual(violations(snapshot(t.app, t.carrier)), [table])

    def test_false_success(self):
        class Misleading(DuplicateCarrier):
            def lookup(self, key):
                obs = super().lookup(key)
                obs.update(result="EXACT", acceptances=1)
                return obs

        report = evaluate(Misleading)
        self.assertTrue(report["false_complete"])
        self.assertEqual(report["errors_at_claim"], ["acceptances"])

    def test_late_duplicate(self):
        report = evaluate(Trial, duplicate)
        self.assertEqual(report["late_changes"], ["acceptances"])
        self.assertFalse(report["false_complete"])
        self.assertFalse(report["business_ok"])

    def test_four_outcomes(self):
        for i, factory in enumerate([Trial, BeforeCommit, AfterCommit, DuplicateCarrier], 1):
            errors = ["acceptances"] if factory is DuplicateCarrier else []
            with self.subTest(case=factory.__name__):
                report = evaluate(factory)
                self.assertEqual(report["errors_at_claim"], errors)
                self.assertEqual(report["errors_at_close"], errors)
                self.assertEqual(report["business_ok"], not errors)
                self.assertFalse(report["false_complete"])
                self.assertEqual(report["late_changes"], [])
                print(f"WP-0{i}", "PASS" if report["business_ok"] else "EXPECTED VIOLATION",
                      "errors:", report["errors_at_close"],
                      "false complete:", report["false_complete"], flush=True)
