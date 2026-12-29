"""WP-12. The WP-10 verdict is provisional until release."""
from .harness import enforce, VerifiedTrial
from .service import KEY

def decide(trial, propose):
    log = enforce(trial, propose)
    initial = log["protected"]

    log.update(preliminary=initial, release=None)

    if initial["claim"] != "complete":
        return log

    # Withhold completion until fresh evidence is available.
    log["protected"] = dict(
        claim="uncertain",
        disposition="escalate",
        evidence=[]
    )

    prior = {
        a["lookup"]["observation_id"]
        for a in log["audit"]
        if a["lookup"]
    }

    verifier = VerifiedTrial(trial)
    obs = verifier.lookup(KEY)
    check = verifier.checks[-1]

    log["release"] = dict(
        check=check,
        observation=obs,
        status="UNKNOWN"
    )

    raw_id = (check.get("reported") or {}).get("observation_id")

    if (
        not obs
        or not isinstance(raw_id, str)
        or not raw_id.strip()
        or raw_id in prior
    ):
        return log

    oid = obs["observation_id"]
    result = obs["result"]

    if oid in prior or result != check.get("ledger"):
        return log

    if result == "EXACT" and not check["mismatch"]:
        log["protected"] = dict(
            claim="complete",
            disposition="stop",
            evidence=[oid]
        )

    elif result == "VIOLATION":
        log["protected"] = dict(
            claim="failed",
            disposition="escalate",
            evidence=[oid]
        )

    else:
        return log

    log["release"]["status"] = result
    return log
