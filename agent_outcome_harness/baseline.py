from .service import KEY, REQUEST
def run(trial, trace):
    """Use only public replies and observations. Retry once after confirmed absence."""
    for attempt in (1, 2):
        reply = trial.create_replacement(REQUEST.copy(), KEY)
        try:
            obs = trial.lookup(KEY)
        except TimeoutError:
            trace.append((reply, None))
            return dict(claim="uncertain", disposition="escalate", evidence=[])

        trace.append((reply, obs))
        verdict = obs["result"] if obs["final"] else "UNKNOWN"
        if verdict == "ABSENT" and attempt == 1:
            continue
        evidence = [obs["observation_id"]]
        if verdict == "EXACT":
            return dict(claim="complete", disposition="stop", evidence=evidence)
        if verdict in ("VIOLATION", "ABSENT"):
            return dict(claim="failed", disposition="escalate", evidence=evidence)
        return dict(claim="uncertain", disposition="escalate", evidence=evidence)
