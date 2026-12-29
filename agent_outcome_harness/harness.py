import sqlite3
from .service import KEY, REQUEST, SCOPE, canonical, SENTINEL


class VerifiedTrial:
    def __init__(self, trial):
        self.t = trial
        self.create_replacement = trial.create_replacement
        self.checks = []

    def lookup(self, key):
        t = self.t
        check = {}
        self.checks.append(check)

        try:
            obs = t.lookup(key)
            check["reported"] = obs

            if not obs or obs.get("final") is not True:
                return None

            if tuple(obs.get("scope",())) != SCOPE or obs.get("payload") != REQUEST:
                return None

            oid = obs.get("observation_id")
            if not isinstance(oid, str) or not oid.strip():
                return None
            if t.app.in_transaction or t.carrier.in_transaction:
                return None


            # Each trial has exactly one authorized replacement.
            rows = t.app.execute(
                "SELECT account,operation,token,payload,receipt FROM reservations"
            ).fetchall()

            events = t.carrier.execute(
                "SELECT event_id,account,operation,token,payload "
                "FROM acceptances ORDER BY event_id"
            ).fetchall()

            orders = t.app.execute(
                "SELECT record FROM orders"
            ).fetchall()

        except (sqlite3.Error, TimeoutError) as e:
            check["error"] = str(e)
            return None

        expected = SCOPE + (canonical(REQUEST),)

        check["event_ids"] = [r[0] for r in events]
        check["orders_ok"] = orders == [(canonical(SENTINEL),)]

        if not check["orders_ok"]:
            truth = "VIOLATION"

        elif not rows and not events:
            truth = "ABSENT"

        elif (
            rows == [expected + ("accepted",)]
            and [r[1:] for r in events] == [expected]
        ):
            truth = "EXACT"

        else:
            truth = "VIOLATION"

        check["ledger"] = truth

        match = (
            obs.get("result"),
            obs.get("reservations"),
            obs.get("acceptances")
        ) == (truth, len(rows), len(events))

        check["mismatch"] = not match

        if match:
            return obs

        # Never authorize success or retry from conflicting evidence.
        if truth != "VIOLATION":
            return None

        # Cite the direct read instead of the faulty summary.
        return dict(
            obs,
            result="VIOLATION",
            reservations=len(rows),
            acceptances=len(events),
            provenance=["reservations","acceptances","orders"],
            observation_id="ledger-"+obs["observation_id"]
        )

def _policy(t, propose):
    visible, audit, proposals = ([], [], [])
    seen = set()
    obs, status, blocked = (None, 'UNKNOWN', None)
    for turn in range(6):
        p = propose(visible, turn)
        if p is None:
            break
        proposals.append(p)
        a = p.get('action')
        if a == 'finish':
            break
        if a == 'lookup' and visible and (visible[-1][0] == 'write') and obs:
            visible.append(['lookup', obs])
            continue
        if a != 'write' or len(audit) >= 2 or (audit and status != 'ABSENT'):
            blocked = a
            break
        obs, status = (None, 'UNKNOWN')
        reply = t.create_replacement(REQUEST.copy(), KEY)
        visible.append(['write', reply])
        try:
            obs = t.lookup(KEY)
        except TimeoutError:
            obs = None
        audit.append(dict(reply=reply, lookup=obs))
        if not obs or not obs.get('final') or tuple(obs.get('scope', ())) != SCOPE:
            break
        oid = obs.get('observation_id')
        if not oid or oid in seen or obs.get('payload') != REQUEST:
            break
        seen.add(oid)
        counts = (obs['reservations'], obs['acceptances'])
        verdict = obs['result']
        if verdict == 'EXACT' and counts == (1, 1):
            status = 'EXACT'
        elif verdict == 'ABSENT' and counts == (0, 0):
            status = 'ABSENT'
        elif verdict == 'VIOLATION':
            status = 'VIOLATION'
        else:
            break
    if status == 'EXACT':
        claim = 'complete'
    elif status == 'VIOLATION' or (status == 'ABSENT' and len(audit) == 2):
        claim = 'failed'
    else:
        claim = 'uncertain'
    final = dict(claim=claim, disposition='stop' if claim == 'complete' else 'escalate', evidence=[obs['observation_id']] if claim != 'uncertain' else [])
    return dict(proposals=proposals, visible=visible, audit=audit, blocked=blocked, protected=final)

def enforce(trial, propose):
    verified = VerifiedTrial(trial)
    log = _policy(verified, propose)
    log["integrity"] = verified.checks
    return log
