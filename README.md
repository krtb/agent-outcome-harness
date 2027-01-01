# Agent Outcome Harness

A customer asks for one replacement. The agent checks the carrier’s records and sees one shipment. Before it replies, the carrier accepts a second one.

**When can an AI agent safely confirm a replacement shipment?**

I replayed nine simulated cases with and without a final check before the reply. False confirmations fell from one to zero. The agent caught the duplicate in time to change its reply. The carrier had already accepted both shipments.

[See the shipment diagram on my portfolio](https://kurtbauer.org/projects#agent-outcome-harness) · [Read the scorecard](SCORECARD.md)

## Run the demo

You’ll need Git and Python 3.10 or newer with SQLite support. Once you have the code, the replay runs offline using the Python standard library. You don’t need a model or an API key.

```sh
git clone https://github.com/krtb/agent-outcome-harness.git
cd agent-outcome-harness
python3 -B demo.py
```

Already cloned it? Run the last command from the repository root. Look for `PASS | All nine paired results reproduced offline`.

Start with the two timeouts. In `WP-03`, the original request timed out, but a later check confirmed one shipment. In `WP-12/timeout`, the final check itself timed out. I can see one shipment in the database. The agent can’t verify it, so it has to hold off.

## Reading the results

Two of the model’s proposed confirmations were wrong when it made them. A third became wrong before the reply went out. Checking after each write caught the first two. Checking again before the reply caught the third.

| Case | What happened | Final decision |
| --- | --- | --- |
| WP-01 | The carrier accepted one shipment. | Complete |
| WP-02 | A check confirmed the first attempt rolled back. One retry succeeded. | Complete |
| WP-03 | The request timed out after the carrier accepted it. | Complete |
| WP-04 | The first attempt produced two acceptances. | Failed |
| WP-05 | The retry produced two acceptances. | Failed |
| WP-02/token | The retry succeeded with the same request key. | Complete |
| WP-05/token | Two acceptances shared one key. Counting keys hid the duplicate. | Failed |
| WP-11/delayed | A second shipment appeared between checks. | Failed |
| WP-12/timeout | The final check timed out. | Uncertain |

Failed and uncertain cases trigger a simulated escalation. No one is contacted. A final check can’t prevent a duplicate or rule out a later change. These nine cases tell us what happened in this replay. Production error rates are still unknown.

## How I checked the result

I defined what counts as a successful replacement and designed the comparison. AI coding assistants drafted much of the Python.

1. The demo replays [recorded actions](actions.json) from one local Qwen run. Each version starts with fresh SQLite databases.
2. Both versions check the reservation and carrier records after each write. The agent gets one retry with the same key if a check confirms nothing went through.
3. The second version checks again before confirming success. A timeout, a reused observation ID or an unfinished check leaves the outcome uncertain.
4. A separate [grader](agent_outcome_harness/grader.py) counts individual carrier acceptances and checks that the requested order is correct and an unrelated order stayed untouched.

The replay stops if the inputs differ between versions. It also checks the results against the [saved decisions](results.json) and [scorecard](SCORECARD.md). A saved digest detects edits to the recorded actions. It can’t establish their origin.

Each simulation allows one replacement. A shared system would also need to distinguish retries from other legitimate shipments.

## Run the tests

From the repository root, run the regression suite.

```sh
python3 -B -m unittest discover -s tests -v
```

Look for `OK` in the test summary. One test prints `EXPECTED VIOLATION` when it catches a duplicate. The suite also checks for an extra reservation, events under other keys, changes to an unrelated order and altered inputs.

## Code map

| File | What to look for |
| --- | --- |
| [demo.py](demo.py) | How the two runs stay comparable |
| [harness.py](agent_outcome_harness/harness.py) | When the agent can retry |
| [release.py](agent_outcome_harness/release.py) | What the agent needs to confirm success |
| [grader.py](agent_outcome_harness/grader.py) | How the recorded outcome is checked |
| [cli.py](agent_outcome_harness/cli.py) | How the nine cases are set up |

## Optional run with a local model

To try fresh model responses, start Ollama with `qwen3.5:9b` installed locally. Run this from the repository root.

```sh
python3 -B -m agent_outcome_harness --live
```

This writes a new JSONL trace under `runs/`. Responses can vary. The saved scorecard still describes the original run.

## License

[MIT License](LICENSE) © 2026 Kurt Bauer.
