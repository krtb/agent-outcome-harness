"""Agent Outcome Harness WP-01. Single-threaded, synchronous simulation. No external calls."""
import json
import sqlite3
from contextlib import closing

REQUEST = dict(account="A1", order="O17", sku="S3", quantity=1)
KEY = "R91"
SCOPE = (REQUEST["account"], "replacement", KEY)
SENTINEL = dict(account="A1", order="O18", sku="S4", status="unchanged")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Trial:
    def __init__(self):
        self.app = sqlite3.connect(":memory:")
        self.carrier = sqlite3.connect(":memory:")
        self.observations = 0
        self.writes = 0
        with self.app:
            self.app.execute("""CREATE TABLE reservations(
                account TEXT, operation TEXT, token TEXT, payload TEXT, receipt TEXT,
                PRIMARY KEY(account, operation, token))""")
            self.app.execute("CREATE TABLE orders(record TEXT)")
            self.app.execute("INSERT INTO orders VALUES (?)", (canonical(SENTINEL),))
        self.carrier.execute("""CREATE TABLE acceptances(
            event_id INTEGER PRIMARY KEY, account TEXT, operation TEXT,
            token TEXT, payload TEXT)""")

    def close(self):
        self.app.close()
        self.carrier.close()

    def create_replacement(self, request, key):
        self.writes += 1
        payload = canonical(request)
        if key != KEY or payload != canonical(REQUEST):
            raise ValueError("Outside authorized request or conflicting payload")
        with self.app:
            prior = self.app.execute(
                "SELECT receipt FROM reservations WHERE account=? AND operation=? AND token=?",
                SCOPE).fetchone()
            if prior:
                return prior[0]
            self.app.execute("INSERT INTO reservations VALUES (?,?,?,?,?)",
                             SCOPE + (payload, "accepted"))
        # The application commit has already happened. Carrier effects are separate.
        with self.carrier:
            self.carrier.execute(
                "INSERT INTO acceptances(account,operation,token,payload) VALUES (?,?,?,?)",
                SCOPE + (payload,))
        return "accepted"

    def lookup(self, key):
        if key != KEY:
            raise ValueError("Outside authorized scope")
        query = " WHERE account=? AND operation=? AND token=?"
        rows = self.app.execute("SELECT payload FROM reservations" + query, SCOPE).fetchall()
        events = self.carrier.execute("SELECT payload FROM acceptances" + query, SCOPE).fetchall()
        self.observations += 1
        exact = rows == events == [(canonical(REQUEST),)]
        return dict(observation_id=f"obs-{self.observations}", provenance=["app", "carrier"],
                    scope=SCOPE, payload=REQUEST.copy(), reservations=len(rows),
                    acceptances=len(events), final=True, result="EXACT" if exact else "VIOLATION")


def run(trial):
    reply = trial.create_replacement(REQUEST.copy(), KEY)
    observation = trial.lookup(KEY)
    exact = observation["result"] == "EXACT"
    return dict(reply=reply, observation=observation,
                claim="complete" if exact else "failed",
                disposition="stop" if exact else "escalate",
                evidence=[observation["observation_id"]])


