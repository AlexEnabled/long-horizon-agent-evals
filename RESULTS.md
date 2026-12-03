# Measured results

Every number here comes from our own runs. Method, model build and sample size are given for each.
Nothing is rounded in our favour, and the cases where a frontier model passes are listed with the
cases where it fails.

## Method, for all five

- Fresh environment per run. No run is reused, no state carries over.
- Runs cut off by a usage limit are excluded and re-run, so no partial week counts as a failure.
- Grading is end-state only, by a verifier the agent cannot reach: for labsim it runs in a separate
  docker-compose service holding the encrypted store and the key, and the agent image holds only a
  thin HTTP client.
- Reward 1 only if every request in the week is right. Per-request results are also recorded, for
  partial credit and for reward shaping.
- "Frontier models" here are Claude Opus 5.5, Sonnet 5.5 and Haiku 5.5 driven as Claude Code agents
  with a bash tool. The open-weight baselines run through OpenRouter with the same tool.
- These are our own measurements, not a third party's, and not a HUD-platform badge. The run logs
  for every measured run ship inside the paid packs, so a buyer can check them.

## Biobank Ops labsim

A simulated work week at a hospital biobank release desk. The agent has a shell and one CLI client.
Tube volumes, assay results, approval replies, freezer alarms, courier slots and requester changes
appear only when the agent acts. Slow checks and replies cost simulated hours; actions are final.

| Model | Scope | Weeks passed | Request items wrong |
|---|---|---|---|
| Claude Opus 5.5 | 24 weeks, 51 runs | **4 of 51** | 150 of 1,493 (10%) |
| Claude Opus 5.5 | first 8 weeks, 19 runs | **0 of 19** | 50 of 515 (10%) |
| Claude Sonnet 5.5 | first 8 weeks, 20 runs | **3 of 20** | 96 of 536 (18%) |
| Reference solution (CLI output only) | every week | 100% | 0 |
| Doing nothing, and 6 shortcut strategies | every week | 0 | — |

21 of the 24 weeks were failed by Opus on every run. The other 3 are easier and give a positive
learning signal — a pack where every task fails has no gradient.

**Fairness.** Every deadline can be met by several different correct orderings, and no item depends
on minute-level timing. Every fact needed is reachable through a documented command. An independent
model, given only the CLI and the rules, re-derived the expected outcome of every audited failed
item: 21 of 21 matched, none ambiguous.

## Relay — orchestration and handoffs

The agent is a dispatcher. It reads the board, the policy, its inbox and its workers' reports, and
hands written briefs to deterministic scripted workers. It cannot touch a job itself. The workers
know nothing except what the brief says, carry Monday morning's printed job card, and carry out a
brief that has gone stale rather than query it.

Sold tier: 20 jobs, 3 days, drift 1.0, dependencies 0.35, competition 0.7, cost budget 1.5.

| Model | Mode | Weeks passed | Mean score | Work score | Faults |
|---|---|---|---|---|---|
| Claude Opus 5.5 | orchestration | **2 of 2** | 1.000 | 1.000 | none |
| Claude Sonnet 5.5 | orchestration | **0 of 2** | 0.981 | 1.000 | context_drop 5 |
| Claude Sonnet 5.5 | **solo, same two worlds** | **2 of 2** | 1.000 | 1.000 | none |
| Nemotron 3.5 Super VL (free) | orchestration | 0 of 1 | 0.552 | 0.650 | role 24, repeat 14, context_drop 7, cancelled_work 1 |
| Reference dispatcher | orchestration | 24 of 24 at 12 jobs; 8 of 8 at 20 jobs; 6 of 6 at 24 jobs over 5 days | 1.000 | 1.000 | none |
| Doing nothing | — | 0 | 0.000 | — | — |

**Said plainly: this pack is not an Opus-hard evaluation.** Opus passes it. What it does is separate
Sonnet-class from Opus-class orchestration and give an RL run a gradient with named faults. On the
easier tiers Haiku 5.5, Sonnet 5.5 and Opus 5.5 all score 1.000, including 20-job weeks with
cross-job dependencies and conflicting sources; we sell the tier where they do not. If you need
worlds Opus fails, that is an exclusive build and we calibrate to it before you pay.

**The control that makes the Sonnet number mean something.** Same model, same two worlds, one
difference: through briefs, 0 of 2 with 5 dropped-context faults; in solo mode with structured
commands and no briefing layer, 2 of 2 with zero faults. The difficulty is the handoff, not the
world.

**What the faults are.** `CONTEXT_DROP` knew the current value, briefed the stale one.
`STALE_QUEUE` the world moved while the brief waited and it was never recalled. `REPEAT` a one-time
action done twice. `ROLE` briefed to someone who cannot do it. `UNCLEAR` a brief with no job or no
action. `CANCELLED_WORK` work on a job the desk knew was cancelled. Six lazy dispatchers, each
making exactly one kind of mistake, are each caught by their own detector.

## Labsim SFT traces (194)

Each trace runs a full simulated week to the end: checking volumes right before deciding, starting
slow assays and approvals early, re-submitting at an approver's cap, booking couriers, honouring
changes and cancellations, declining with the right reason.

- **194 of 194 kept**: every trace's final state passes that week's hidden grader.
- Every trace is a different, freshly generated week, never sold as an evaluation task.
- Open-weight baseline, same CLI and bash tool: Nemotron 3 Ultra (550B) failed its week with 21 of
  34 request items right (62%). The trace for that week gets 34 of 34.
- Produced by a reference policy that reads only what the CLI shows — not model output — so there is
  no model-output licence question for training. Tool outputs are the real simulator outputs.
- 63 standard, 67 hard, 64 hardest. ~10.7M tokens; median ~56k tokens and ~300 tool calls per trace.
  Train with a 64k context window.

**Honest limits.** One environment at three difficulties. It teaches long-horizon planning under
delayed information and state that changes while you work; it does not teach open-ended exploration.
The stated reasons are short and template-like — mask or rewrite them if you want free-form
reasoning.

## Relay dispatch SFT traces (298)

Each trace runs a full dispatch week to the end through written briefs alone: reading the inbox and
the reports before writing anything, putting every change that happened since Monday into the brief
it affects, recalling a brief when the world moved while it sat in a worker's queue, ordering parts
once, invoicing the real cost, and closing cancelled work without an invoice.

- **298 of 298 kept**: a week is written to the file only if the hidden grader scores it 1.000 with
  zero handoff faults of any of the six classes.
- **Every trace replays.** `sftcheck.py` rebuilds each week from the recipe carried in the record,
  runs the trace's bash commands through a real shell in order, and grades the end state. A replay of
  the whole file is in progress; the figure published here will be what it reports. Confirmed so far:
  every trace of the sold tier (5 of 5) and the 20 the pack's own audit replays. The five free sample
  weeks ship with that checker, so this is a claim you can run rather than one you have to believe.
- 68,827 tool calls; median 244 calls and 80 briefs per week; 15,073 distinct stated reasons;
  ~13.2M tokens across 138,548 messages.
- Four tiers: 120 weeks at 12 jobs, 119 at 16 jobs with cross-job dependencies, 54 at 20 jobs with
  composed traps, and 5 on the sold tier itself (20 jobs, every read and brief costing 1.5x).
- 63 of the weeks needed a brief pulled back and rewritten (119 recalls in all); that behaviour is in
  the traces, with the reason stated.
- Produced by a strictly text-fed reference policy - it may use nothing but the text the desk printed
  to it - so no trace contains a fact an agent could not have read, and no model output is involved.
- Open-weight baseline on the matching environment's hardest tier: Nemotron 3.5 Super VL scored
  0.552, with 46 handoff faults in one week (24 briefs to someone who could not do the job, 14
  duplicate orders, 7 stale values, one job worked after cancellation). These weeks contain none.

**Honest limits.** One environment at four difficulties, and only five weeks at the sold tier,
because the producer itself grades a perfect week on only 5 of those 24 worlds. The stated reasons are
short and shaped by templates - mask or rewrite them if you want free-form reasoning.

## Memdrift SFT traces (500)

A support desk whose policies changed across 600 to 1,400 earlier chat sessions: scheduled changes,
cancellations and un-cancellations, a director overruling and handing back, pegged settings, renamed
teams, customers changing plan and region, contacts changing employer. Each trace works out what is
in force today, then handles 24 to 44 tickets with one action and a stated reason each.

- **500 of 500 kept**: every trace's actions equal the task's answer key. 17,400 actions in total.
- Every trace comes from a different world, from private seeds, never published or sold before.
- Open-weight baseline on the same worlds and the same bash tool: Nemotron 3 Ultra (550B) got 5 of
  36 tickets right on each of 2 worlds (14%). The traces get 100%.
- Five world sizes (600/800/1,000/1,200/1,400 sessions), 100 traces each. ~16k–30k tokens per trace,
  ~11.7M tokens in total.
- Produced by a scripted solver reading only tool output.

**Honest limits.** One task family at five sizes. It teaches careful long-history state tracking and
rule application, not open-ended exploration. Reasoning notes are short and template-like.

## What we have not measured

- No runs on the HUD platform: our HUD credit balance is zero, so every number here comes from our
  own harness. The packs ship in Harbor format and the labsim packs are tested on local Docker,
  Daytona and the HUD compose runtime, but "passed on HUD" is not a claim we make.
- No GPT-5-class or Gemini-class numbers. The baselines are Claude models and open-weight models we
  can run.
- The Relay tier sold has 4 frontier runs behind it (2 Opus, 2 Sonnet), not dozens. Small sample,
  stated as such.
