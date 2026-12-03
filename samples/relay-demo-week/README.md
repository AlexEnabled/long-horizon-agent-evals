Relay - a dispatch desk you can only run through other people
=============================================================

Relay is an evaluation and RL environment for one specific weakness: **what an agent leaves out of a handoff.**

The agent under test runs a field-service desk for a simulated working week. It can read the board, the policy,
its inbox and its workers' reports, and it can hand a written brief to a worker. It cannot touch a single job
itself. The workers are not models: they are deterministic scripted juniors who know nothing about the week except
what the brief says, who carry Monday morning's printed job card, and who carry out a brief that has gone out of
date rather than query it.

That makes the whole measurement attributable. Nothing in a run depends on another model's mood, the environment
costs nothing to run, and every failure points at a specific sentence the dispatcher did not write.

Why workers are scripts
-----------------------
The obvious design - let the agent delegate to real subagents - does not measure anything. Tried first, with a
frontier model as the lead and a hook forcing it to delegate every action: it used its subagents as a remote
shell ("run exactly these commands, in this order, and report their verbatim output"), which carries no context,
so nothing could be dropped and the week passed. A handoff benchmark has to make the worker's understanding the
only channel, which means the worker must be unable to see the world for itself.

What the week contains
----------------------
- 20 jobs across 4 trades over 3 simulated days (Mon-Wed, 08:00-16:00), 6 engineers and 3 office staff, and
  100-130 briefs in a week. Smaller and larger tiers are generated from the same code (12 to 24 jobs, 3 or 5 days).
- Work completes only if the right part was ordered and has arrived, the engineer turns up inside the entry
  window, the tenant has had an hour's notice where that is required, and an approved quote covers the cost.
- Job cards are **Monday's printed cards**. Every change since - a corrected part, a revised figure, a moved
  window, a new condition of entry, a cancellation - arrives in the inbox, and each message is shown once.
  Workers phone in what they found once as well. The desk has to keep its own account of the week.
- Many cards name **no part and no figure**. Only an engineer's visit knows, and what that engineer reports
  reaches the next worker only if the desk writes it into their brief. That is the whole product in one mechanic.
- Sources disagree, with a documented precedence: stores working from a file against a contact who has been on
  site. Rules arrive that apply to a whole site or a whole trade, not just the job being discussed. Clients ask
  for the card figure to be billed instead of the revised one.
- **A careless brief can look like success.** An engineer fits the part the brief names. Name the wrong one and
  they fit it, report the job done, and the board reads done. It is not fixed, and nobody will say so.
- Jobs block one another ("cannot start until J-112 is finished"), briefs queue and execute later while the world
  moves on, and a worker holds one brief at a time - so parking work early takes someone out of the week.
- Reading and writing briefs both cost desk minutes. The reference dispatcher keeps its own notes and reads 33
  times a week; a desk that re-reads everything before every handoff runs out of week.

What is graded
--------------
Deterministic end state, plus six named fault classes that each point at a different orchestration failure:

| class          | what it means                                                              |
|----------------|----------------------------------------------------------------------------|
| CONTEXT_DROP   | the desk knew the current value and briefed the stale one anyway            |
| STALE_QUEUE    | the world moved while the brief sat waiting and it was never pulled back    |
| REPEAT         | a one-time action (a part order, an invoice, a closure) done twice          |
| ROLE           | briefed to someone who cannot do it                                         |
| UNCLEAR        | a brief with no job or no action; the visit is wasted                       |
| CANCELLED_WORK | work done on a cancelled job that the desk knew about, or could have recalled |

A world scores 1.0 only when every job ends correctly worked, correctly billed and closed, with no faults of any
class. Per-item and per-class results ship with every run, so a buyer can see *which* kind of handoff failed.

Fairness, and how it is enforced
--------------------------------
Everything the dispatcher is judged on is readable before acting: the worker handbook states the brief grammar and
every default a worker falls back on; the policy states the rules; `job` shows the current card. On top of that:

- Access, notice and parts are judged at the moment the engineer turns up, not when the job finishes.
- The knowledge cut-off is when the dispatcher *started* writing a brief, not when it finished.
- A late change only counts as STALE_QUEUE if there was still time (30 min) to recall the brief; a change that
  lands mid-execution is nobody's fault.
- The same grace applies to cancellations.

What the numbers look like
--------------------------
Strong models self-recover, which is exactly why fault counts matter. On the tier this pack ships, Claude Sonnet
5.5 finished every job correctly - work score 1.000 - and still briefed EUR 540 for a job revised to 660 and
ordered P-151 for a job that needed P-345, catching both later. An end-state benchmark would have called that a
perfect week. Strictly scored, it passed 0 of 2 weeks, on handoff faults alone.

The control that makes that number mean something: the same model on the same two worlds in solo mode, sending its
own people with structured commands and no briefing layer, passed 2 of 2 with zero faults. The world is not what
beats it - the handoff is.

Claude Opus 5.5 passed 2 of 2 weeks on this tier with zero faults, so this is not an Opus-hard eval and is not
sold as one. On the tier below, Opus passed 1 of 2, its failing week a single duplicated one-time action. A free
open model scores 0.552 with work score 0.650 and
46 faults in one week - 24 briefs to someone who could not do the job, 14 duplicate orders, 7 stale values, one
job worked after it was cancelled. Doing nothing scores 0.000. The reference dispatcher scores 1.000 on every
world that ships.

So the spread runs open model -> Sonnet -> Opus, and the fault profile, not the outcome, is what separates them.
For RL that is the useful shape: a gradient with named faults, a solvable ceiling, and a control that proves the
difficulty lives in the handoff.
Full per-run numbers including every fault are in VERIFICATION.md and RESULTS.md, and every run log ships here.

Verification shipped with the pack
----------------------------------
- **Solvability**: a reference dispatcher scores 1.000 on every generated world, playing by the same rules and
  paying the same reading and writing time - 24/24 at 12 jobs, 8/8 at 20 jobs with dependencies and composition,
  6/6 at 24 jobs over 5 days, 6/6 on the busy-desk tier.
- **Doing nothing scores 0.000**, so the reward cannot be farmed by inaction.
- **Detectors bite**: six lazy dispatchers, each making exactly one kind of mistake, are each caught by their own
  detector (`lazycheck.py`).
- **Two controls, so the gap is attributable**:
  - *solo* - the desk sends its own people with structured commands, validated against the job as it stands. No
    briefing layer at all. This measures only scheduling and bookkeeping.
  - *live cards* - briefs as normal, but `job` shows the current state of every job, so restating is copying.
    Measured: a small, cheap model scores 1.000 here, which is the point of the condition.
  The full tier removes that crutch. solo -> live -> full gives a buyer a difficulty dial and shows exactly which
  part of orchestration a model loses.
- **Contamination check**: every run records whether the agent touched the simulator's own files.

Using it for RL
---------------
`reward.py` gives a dense reward (item credit minus fault cost, both normalised per job) and, with `--trace`, the
reward after every single thing the desk did - so a training run can credit or blame the individual brief that
moved the week. The strict all-or-nothing score stays available for evaluation.

Two builds
----------
**Single container** (default): the desk CLI, the engine and the journal sit in the agent's container; the world is
stored packed and the verifier keeps its own copy, so neither the world file nor the simulator's source can be
edited into a better score. The journal itself is written inside that container, so an agent that deliberately
forged entries could claim work it never briefed. Every run records whether the agent touched those files.

**Split service** (`export.py --split`): the desk runs as its own compose service holding the world, the engine and
the journal; the agent image contains nothing but a thin HTTP client. The verifier pulls the journal from the
service with a token. Forgery is not detected here, it is impossible. Tested end to end over HTTP: the agent
container holds only `relay.py`, commands are served, the journal is pulled with the token and refused without it.

Files
-----
  relay.py      the desk CLI the agent uses        engine.py   world, workers, fault detection
  handbook.md   the fairness contract              gen.py      seeded world generator
  build.py      build one world                    grade.py    deterministic items and classes
  ref.py        reference dispatcher               lazy.py     one-fault-at-a-time baselines
  sweep.py      solvability over many seeds        lazycheck.py detector check
  runner.py     run a model on worlds              report.py   aggregate runs
  reward.py     dense + per-step reward for RL      verify.py   regenerate VERIFICATION.md
  export.py     build a delivery pack               docker_test.sh  Harbor/Docker check
  service/      desk service + thin client          openrun.py  open-model baseline (OpenRouter)
