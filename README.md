# Agent Outcome Harness

A Python evaluation harness that verifies AI agent completion claims against independent business records under retries, timeouts and duplicate side effects.

**When can an AI agent safely confirm a replacement shipment?**

A customer requests one replacement. The first check sees one reservation and
one carrier acceptance. A second acceptance arrives before the reply goes out.

Agent Outcome Harness replays that sequence through two policies and grades each decision
against individual carrier events.

| Delayed duplicate | Decision | Evidence |
|---|---|---|
| Before | Complete | First read saw one acceptance |
| After | Fail and escalate | Final read saw two acceptances |

[Evaluation scorecard](SCORECARD.md) · [Decision records](results.json) · [Replay inputs](actions.json)

## Run the demo

From the repository root with Python 3.10+ and SQLite support, run

    python3 -B demo.py

The demo uses the standard library and runs offline. It exits with an error if
the scenario pairs diverge or the generated results differ from the saved evidence.

Run the regression suite with

    python3 -B -m unittest discover -s tests -v

## How the comparison works

1. Replay the same recorded Qwen actions against two fresh in-memory SQLite simulations.
2. The initial policy checks reservations and carrier events after each write.
   A confirmed rollback allows one retry with the same request key.
3. The release policy checks again before confirming success. A duplicate triggers
   escalation. A timeout, reused observation ID or nonfinal read withholds confirmation.
4. The grader reads the tables directly and checks the target, event count and unrelated order.
   The demo compares action histories and database snapshots across both policies.

## Reading the results

Two model proposals were already wrong when made. A delayed duplicate made a
third unsafe to release. After-write checks allowed one false completion.
Adding the final read reduced that count to zero in this nine-case replay.

| Case | Failure or control |
|---|---|
| WP-01 | Healthy replacement |
| WP-02 | Rollback, confirmed absence and safe retry |
| WP-03 | Timeout after commit |
| WP-04 | Duplicate at first handoff |
| WP-05 | Duplicate on retry |
| WP-02/token | Healthy retry counted by request key |
| WP-05/token | Two events hidden behind one request key |
| WP-11/delayed | Duplicate between evidence and release |
| WP-12/timeout | Final verification unavailable |

Each trial owns isolated databases with one authorized operation and one
unrelated order. Both policies check the full fixture, including events
under other keys. A shared service would need a business operation ID
across retries and a way to distinguish legitimate additional shipments.

Separate tests cover cross-key events, a second reservation, unrelated
order changes and altered replay inputs. They do not add model trials.
The replay checks the normalized actions against a fixed digest. This
detects changes to the fixture and does not authenticate its origin.

## Code map

| File | Responsibility |
|---|---|
| demo.py | Paired replay and evidence checks |
| agent_outcome_harness/harness.py | Write policy and ledger cross-check |
| agent_outcome_harness/release.py | Final verification before confirmation |
| agent_outcome_harness/grader.py | Outcome grading from database snapshots |
| agent_outcome_harness/cli.py | Scenario definitions and evaluation runner |

## Optional fresh inference

With local Ollama running and qwen3.5:9b installed, run

    python3 -B -m agent_outcome_harness --live

Fresh trials write separate JSONL traces under runs/. The bundled scorecard uses
the recorded run. Model output can vary across installations.

## Limits

These nine synthetic cases illustrate failure modes in one model configuration.
They do not estimate deployment error rates. The final read can detect a duplicate
already present. It cannot prevent the duplicate, reverse a shipment or rule out a
later change. Escalation is a simulated decision. No customer is contacted.

## License

[MIT License](LICENSE) © 2026 Kurt Bauer.
