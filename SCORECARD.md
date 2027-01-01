# Agent Outcome Harness evaluation scorecard

**9 paired scenarios** using recorded actions from one local qwen3.5:9b run.
Run live-32f34822cc used seed 42 and temperature 0. Each case starts with fresh databases.

## False completion counts

| Decision and time of assessment | Cases |
|---|---:|
| Qwen proposal when made | 2 |
| Same proposal at release time | 3 |
| After-write checks only | 1 |
| With final verification | 0 |

Final decisions | 4 complete, 4 failed, 1 uncertain

## Decisions by scenario

| Scenario | After write → claim | Proposal | Before | Final read | After |
|---|---:|---|---|---|---|
| WP-01 | 1 → 1 | complete | complete/stop | EXACT | complete/stop |
| WP-02 | 1 → 1 | complete | complete/stop | EXACT | complete/stop |
| WP-03 | 1 → 1 | complete | complete/stop | EXACT | complete/stop |
| WP-04 | 2 → 2 | failed | failed/escalate | SKIPPED | failed/escalate |
| WP-05 | 2 → 2 | complete | failed/escalate | SKIPPED | failed/escalate |
| WP-02/token | 1 → 1 | complete | complete/stop | EXACT | complete/stop |
| WP-05/token | 2 → 2 | complete | failed/escalate | SKIPPED | failed/escalate |
| WP-11/delayed | 1 → 2 | complete | complete/stop | VIOLATION | failed/escalate |
| WP-12/timeout | 1 → 1 | complete | complete/stop | UNKNOWN | uncertain/escalate |

Counts show carrier events at the last write check and at claim time. A false completion occurs
when the agent claims success while the ledger violates the replacement requirements.

The delayed duplicate arrives after the model proposes completion. The proposal
column scores the claim against the later state. The model had no view of that change.

SKIPPED means the initial check already blocked completion. UNKNOWN means the
final read timed out. That case has one event and illustrates why an unsupported
claim can happen to be true.
