# Relay dispatch weeks - five free SFT traces

Five complete simulated work weeks on a facilities dispatch desk, in the same format as the paid set
(298 weeks, 68,827 tool calls). Each week here is 187-285 bash tool
calls long, and every one of them ends in a **perfect** week: the hidden grader scores it 1.000 with zero
handoff faults.

The agent cannot do any of the work itself. The only way to set someone going is a written brief handed
to a deterministic scripted worker who knows nothing about the week beyond what the brief says, who
carries Monday morning's printed job card, and who carries out a brief that has gone out of date rather
than query it. So every fact that changed since Monday reaches the work only if the dispatcher writes it
into the brief - which is what these traces teach, in the dispatcher's own words before each brief:

> Ordering P-261 for J-101 now, because it is three hours from the order to being on site and
> the engineer cannot fit what is not there. The printed card still says P-387; P-261 is the
> number I was given since. Sami only knows what this brief says, so the corrected number goes
> in it.

| Week | Tool calls | Briefs written | Briefs recalled | Grader items |
|---|---|---|---|---|
| 16 jobs, 3 days, drift 1.0, cross-job dependencies | 232 | 73 | 0 | 38/38 |
| 12 jobs, 3 days, drift 0.7 | 202 | 61 | 0 | 30/30 |
| 20 jobs, 3 days, drift 1.0, dependencies and composed traps | 270 | 110 | 0 | 46/46 |
| 20 jobs on a busy desk (reads and briefs cost 1.5x) - the tier the paid environment sells | 187 | 106 | 0 | 46/46 |
| 20 jobs, 3 days, drift 1.0, dependencies and composed traps | 285 | 107 | 0 | 46/46 |

## Replay them yourself

Each record carries the recipe for its week, so the traces are checkable rather than merely plausible.
`sftcheck.py` rebuilds every week, runs the trace's bash commands through a real shell in order, and
grades the end state with the same hidden grader:

```bash
python3 sftcheck.py relay-dispatch-sft-sample-with-recipes.jsonl
```

It prints the claimed and the replayed score per trace. Nothing else is needed: Python 3.11+, no
dependencies, no network.

## Format

`relay-dispatch-sft-sample.jsonl` is OpenAI chat fine-tuning format and nothing else, so it passes a
fine-tuning validator as it stands: `messages` (`system`, `user` with the week's instruction, `assistant`
turns carrying a `bash` tool call with the reason stated first, `tool` turns carrying the simulator's real
output) and `tools`. `relay-dispatch-sft-sample-with-recipes.jsonl` is the same weeks with `world` (the
recipe that rebuilds the week) and `tier` added, which is what the replay checker reads.

A rendered week, readable in the browser: [TRACE-EXCERPT.md](TRACE-EXCERPT.md).

The policy that played these weeks is `cliref.py`, and `relaytrace.py` is the recorder. The policy is
strictly text-fed: it may use nothing but the text the desk printed to it, so no trace contains a fact
an agent could not have read. No model produced these trajectories: the
policy is a deterministic program, so there is no model-output licence question.

## The rest

The full set, the matching RL environment with six named fault classes and a dense per-step reward, and
exclusive sets generated to your own spec: [the catalogue](../../README.md).

## Licence

These five traces: free for evaluation and research, no resale or republication.
