# Memdrift long-horizon SFT traces (500)

500 supervised fine-tuning trajectories of a shell agent working a support desk whose policies changed across
600 to 1,400 earlier chat sessions. In each trace the agent reads the house rules, searches the history,
works out which settings are in force today (scheduled changes, cancellations, un-cancellations, a director
overruling and handing settings back, pegged settings, renamed teams, customers changing plan and region,
contacts changing employer), then handles a queue of 24 to 44 tickets with one action each and a stated reason.

## Verified
- Every trace's actions equal the task's answer key: 500 of 500 kept, 17,400 actions in total
  (9,695 escalations, 4,700 credits, 2,005 refunds, 1,000 infeasible).
- Every trace comes from a different world (private seeds, never published or sold before).
- Traces are produced by a scripted solver that reads only what the tools show, not model output, so there is no
  model-output licence question for training.

## What it teaches (measured)
Open-weight baseline on the same worlds and the same bash tool (same 60k-character output cap as the traces, up to 150 steps):
Nemotron 3 Ultra (550B) got 5 of 36 tickets right on each of 2 worlds (14%). The traces get 100%.

## Format
OpenAI chat fine-tuning JSONL, one trace per line: `{"task", "messages": [system, user, assistant (tool_calls),
tool, ...], "tools": [bash]}`. Tool outputs are the real command outputs.

| file | traces | sessions per world | tickets | median size |
|---|---|---|---|---|
| data/traces-s600-t24.jsonl | 100 | 600 | 24 | ~16k tokens |
| data/traces-s800-t30.jsonl | 100 | 800 | 30 | ~20k tokens |
| data/traces-s1000-t36.jsonl | 100 | 1,000 | 36 | ~23k tokens |
| data/traces-s1200-t40.jsonl | 100 | 1,200 | 40 | ~27k tokens |
| data/traces-s1400-t44.jsonl | 100 | 1,400 | 44 | ~30k tokens |

About 11.7M tokens in total. `manifest.json` lists counts; `sample-5-traces.jsonl` has one trace per world size.

## Honest limits
- One task family (support-policy drift) at five sizes. The traces teach careful long-history state tracking and
  rule application; they do not teach open-ended exploration or recovery from mistakes.
- Reasoning notes are short and template-like; mask or rewrite them if you want free-form reasoning.

## Licence
Non-exclusive licence for training and evaluation inside your organisation; no resale or publication of the data.
Exclusive fresh batches (different seeds, your chosen sizes) are available by offer.
