# Labsim long-horizon SFT traces (194)

194 supervised fine-tuning trajectories of a shell agent running a full simulated work week at a hospital biobank
release desk. Nothing is in files: tube volumes, assay results, approval replies, freezer alarms, courier slots and
requester changes appear only when the agent acts, and every command costs simulated time. Each trace reads the
week's rules, then handles every request of the week (24 to 40) to the end: checking volumes right before deciding,
starting slow assays and approvals early, re-submitting at an approver's cap, booking couriers, honouring changes
and cancellations, and declining with the right reason.

## Verified
- Every trace's final state passes the week's hidden grader: 194 of 194 kept.
- Every trace is a different, freshly generated week (never sold as an evaluation task).
- Produced by a reference policy that uses only what the CLI shows, not model output, so there is no model-output
  licence question for training. Tool outputs are the real simulator outputs.

## What it teaches (measured)
- Open-weight baseline, same CLI and bash tool: Nemotron 3 Ultra (550B) failed its week, with 21 of 34 request items
  right (62%). The trace for that week gets 34 of 34.
- Context: on evaluation weeks from the same generator and depths, Claude Opus 5.5 failed 21 of 24 weeks on every
  run (sold separately as the Biobank Ops labsim packs). These training weeks themselves were not run on Opus.

## Format
OpenAI chat fine-tuning JSONL, one trace per line: `{"task", "messages": [system, user, assistant (tool_calls), tool,
...], "tools": [bash]}`. Read-only checks between two actions are one shell call; each action has a one-line reason.

| file | traces | difficulty | requests per week |
|---|---|---|---|
| data/labsim-traces-standard.jsonl | 63 | standard | 24-28 |
| data/labsim-traces-hard.jsonl | 67 | hard | 28-34 |
| data/labsim-traces-hardest.jsonl | 64 | hardest | 31-40 |

About 10.7M tokens in total; median about 56k tokens and 300 tool calls per trace (range 250-339). Train with a
64k context window. `sample-3-traces.jsonl` has one trace per difficulty; `manifest.json` lists counts.

## Honest limits
- One environment (biobank release desk) at three difficulties. It teaches long-horizon planning under delayed
  information and state that changes while you work; it does not teach open-ended exploration.
- Reasons are short and template-like; mask or rewrite them if you want free-form reasoning.

## Licence
Non-exclusive licence for training and evaluation inside your organisation; no resale or publication of the data.
Exclusive fresh batches (new weeks, your chosen difficulty) are available by offer.
