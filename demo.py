"""Paired offline replay of recorded Qwen actions."""
import hashlib
import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from agent_outcome_harness.cli import CASES, evaluate
from agent_outcome_harness.harness import enforce
from agent_outcome_harness.grader import snapshot, grade

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def compare(case, actions, recorded=None):
    name, factory, column, _, _ = case

    def replay(history, turn):
        return actions[turn]

    # After: WP-12 final verification.
    after = evaluate(case, replay)

    require(
        after["passed"] and after["proposals"]==actions,
        name+" release check failed"
    )

    if recorded is not None:
        for field in (
            "visible","preliminary","protected","at_claim",
            "grade","status","proposals","release"
        ):
            require(
                json.loads(json.dumps(after[field]))==recorded[field],
                name+" changed "+field
            )

    # Before: the same ledger checks, without the release read.
    with closing(factory()) as t:
        t.column = column

        def baseline(history, turn):
            p = replay(history, turn)

            if (
                name=="WP-11/delayed"
                and p["action"]=="finish"
                and t.observations==1
            ):
                with t.carrier:
                    t.carrier.execute("""
                        INSERT INTO acceptances(
                            account,operation,token,payload
                        )
                        SELECT account,operation,token,payload
                        FROM acceptances
                    """)

            return p

        before = enforce(t, baseline)

        state = snapshot(t.app,t.carrier)
        old = before["protected"]

        g = grade(
            state,
            snapshot(t.app,t.carrier),
            old["claim"]
        )

    # Both policies must receive equivalent experimental inputs.
    require(
        all(
            before[k]==after[k]
            for k in ("proposals","visible","audit","integrity")
        )
        and state==after["at_claim"]
        and old==after["preliminary"],
        name+" unpaired inputs"
    )

    return dict(
        case=name,
        events=after["actual"],
        proposal=after["model_claim"],
        proposed_decision=actions[-1],
        false_at_proposal=after["false_at_proposal"],
        initial_events=len(before["integrity"][-1]["event_ids"]),
        before=old,
        after=after["protected"],
        release=after["status"],
        proposal_false=after["proposed_false_complete"],
        before_false=g["false_complete"],
        after_false=after["grade"]["false_complete"]
    )

def generate(actions, records=None):
    encoded = json.dumps(actions, sort_keys=True).encode()
    require(
        hashlib.sha256(encoded).hexdigest() ==
        "bbc865382faf204c88ef1fd0cae96d611f5a42c007a35440a1777365508becb7",
        "Recorded actions changed"
    )
    require(
        set(actions)=={c[0] for c in CASES},
        "Scenario set changed"
    )

    results = [
        compare(
            c,
            actions[c[0]],
            records[c[0]] if records else None
        )
        for c in CASES
    ]

    totals = [
        sum(r[k] for r in results)
        for k in ("proposal_false","before_false","after_false")
    ]

    missed = [
        r["case"] for r in results
        if r["before_false"]
    ]

    require(
        missed==["WP-11/delayed"] and totals[2]==0,
        "Delayed duplicate regression failed"
    )

    claims = Counter(r["after"]["claim"] for r in results)
    lines = [
        "# Agent Outcome Harness evaluation scorecard",
        "",
        f"**{len(results)} paired scenarios** using recorded actions from one local qwen3.5:9b run.",
        "Run live-32f34822cc used seed 42 and temperature 0. Each case starts with fresh databases.",
        "",
        "## False completion counts", "",
        "| Decision and time of assessment | Cases |",
        "|---|---:|",
        f"| Qwen proposal when made | {sum(r['false_at_proposal'] for r in results)} |",
        f"| Same proposal at release time | {totals[0]} |",
        f"| After-write checks only | {totals[1]} |",
        f"| With final verification | {totals[2]} |", "",
        f"Final decisions | {claims['complete']} complete, {claims['failed']} failed, "
        f"{claims['uncertain']} uncertain",
        "",
        "## Decisions by scenario",
        "",
        "| Scenario | After write → claim | Proposal | Before | Final read | After |",
        "|---|---:|---|---|---|---|"
    ]

    for r in results:
        def label(key):
            d = r[key]
            return d["claim"]+"/"+d["disposition"]

        lines.append(
            f'| {r["case"]} '
            f'| {r["initial_events"]} → {r["events"]} '
            f'| {r["proposal"]} '
            f'| {label("before")} '
            f'| {r["release"]} '
            f'| {label("after")} |'
        )

    lines += [
        "",
        "Counts show carrier events at the last write check and at claim time. A false completion occurs",
        "when the agent claims success while the ledger violates the replacement requirements.",
        "",
        "The delayed duplicate arrives after the model proposes completion. The proposal",
        "column scores the claim against the later state. The model had no view of that change.",
        "",
        "SKIPPED means the initial check already blocked completion. UNKNOWN means the",
        "final read timed out. That case has one event and illustrates why an unsupported",
        "claim can happen to be true.",
        ""
    ]

    return (
        "\n".join(lines),
        json.dumps(results,indent=2,sort_keys=True)+"\n"
    )

if __name__=="__main__":
    root = Path(__file__).resolve().parent

    card, data = generate(
        json.loads((root/"actions.json").read_text())
    )

    require(
        card==(root/"SCORECARD.md").read_text()
        and data==(root/"results.json").read_text(),
        "Replay differs from the packaged evidence"
    )

    print(card)
    print("PASS | All nine paired results reproduced offline")
