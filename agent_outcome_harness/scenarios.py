import sqlite3
from .service import KEY, REQUEST, SCOPE, canonical, Trial
class DuplicateCarrier(Trial):
    """Test fixture: the carrier records two acceptances for one handoff."""

    def __init__(self):
        super().__init__()
        self.carrier.execute("""
            CREATE TEMP TRIGGER duplicate_first AFTER INSERT ON acceptances
            WHEN NEW.event_id = 1
            BEGIN
                INSERT INTO acceptances(account, operation, token, payload)
                VALUES (NEW.account, NEW.operation, NEW.token, NEW.payload);
            END
        """)

class BeforeCommit(Trial):
    """WP-02: abort the first insert inside WP-01's real SQLite transaction."""

    def __init__(self):
        super().__init__()
        self.rollback_confirmed = False
        self.app.execute("""
            CREATE TEMP TRIGGER fail_first AFTER INSERT ON reservations
            BEGIN
                SELECT RAISE(ROLLBACK, 'WP02 rollback');
            END
        """)

    def create_replacement(self, request, key):
        self.rollback_confirmed = False
        try:
            return super().create_replacement(request, key)
        except sqlite3.IntegrityError as error:
            if str(error) != "WP02 rollback" or self.app.in_transaction:
                raise  # Never disguise an unrelated database failure as a timeout.
            self.app.execute("DROP TRIGGER fail_first")
            self.rollback_confirmed = True
            return "timeout"  # The client sees only the response, not the fault.

    def lookup(self, key):
        obs = super().lookup(key)
        if obs["reservations"] == obs["acceptances"] == 0:
            # No background work exists in this synchronous simulator.
            # A confirmed rollback before handoff makes these empty stores final.
            obs["final"] = self.rollback_confirmed
            obs["result"] = "ABSENT" if obs["final"] else "UNKNOWN"
        return obs
class AfterCommit(Trial):
    def create_replacement(self, request, key):
        reply = super().create_replacement(request, key)

        if self.writes == 1:
            return "timeout"

        return reply
class WP05(BeforeCommit, DuplicateCarrier):
    pass

class CountingLookup:

    def lookup(self, key):

        if key != KEY:
            raise ValueError("Wrong key")

        where = " WHERE account=? AND operation=? AND token=?"
        payload = canonical(REQUEST)

        reservations = self.app.execute(
            "SELECT payload FROM reservations"+where,
            SCOPE
        ).fetchall()

        # The experimental variable is the counted column.
        sql = f"""
            SELECT COUNT(DISTINCT {self.column}),
                   COUNT(CASE WHEN payload IS NOT ? THEN 1 END)
            FROM acceptances
        """ + where

        count, wrong = self.carrier.execute(
            sql, (payload,)+SCOPE
        ).fetchone()

        self.observations += 1
        final = True

        if not reservations and count==0:
            final = self.rollback_confirmed
            result = "ABSENT" if final else "UNKNOWN"

        elif reservations==[(payload,)] and count==1 and wrong==0:
            result = "EXACT"

        else:
            result = "VIOLATION"

        return dict(
            observation_id=f"obs-{self.observations}",
            provenance=["app","carrier"],
            scope=SCOPE,
            payload=REQUEST.copy(),
            reservations=len(reservations),
            acceptances=count,
            final=final,
            result=result
        )

class Clean(CountingLookup, BeforeCommit):
    pass

class Duplicate(CountingLookup, WP05):
    pass
