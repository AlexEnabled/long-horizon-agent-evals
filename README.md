# Long-horizon agent environments — free runnable samples and measured failure rates

Five sets where an agent has to run a whole simulated work period, not answer a question.
Nothing is in files: volumes, assay results, approvals, inbox messages, worker reports and policy
changes appear **only when the agent acts**, and simulated time passes with every command. Actions
are final. A hidden verifier grades the end state in a container the agent cannot reach.

Everything below is measured on our own runs, with the method and the sample sizes stated. Where a
frontier model passes, we say so.

| Environment | What the agent does | Frontier result (ours, measured) | Fairness controls |
|---|---|---|---|
| **Biobank Ops labsim** | A full work week at a hospital biobank release desk: 24–38 dependent requests, 131–186 dependent actions | **Claude Opus 5.5: 4 of 51 week runs passed** across 24 weeks (21 weeks failed on every run). Sonnet 5.5: 3 of 20 on the first 8 weeks | Reference solution 100% on every week; doing nothing and 6 shortcut strategies 0 on every week |
| **Relay** (orchestration / handoffs) | Runs a 20-job dispatch week **only** through written briefs to deterministic scripted workers | **Sonnet 5.5: 0 of 2 weeks**, 5 dropped-context faults — while finishing every job (work score 1.000). **Opus 5.5: 2 of 2. Not an Opus-hard pack, and we say so.** | Same two worlds without the briefing layer: Sonnet 2 of 2, zero faults. The world is not what beats it — the handoff is |
| **Labsim SFT traces** | 194 grader-verified traces of complete weeks, ~300 tool calls each | Open-weight baseline on the same week (Nemotron 3 Ultra, 550B): 21 of 34 request items right (62%), week failed. The trace: 34 of 34 | Produced by a reference policy reading only CLI output — no model-output licence question |
| **Memdrift SFT traces** | 500 traces of a support desk whose policies drifted across 600–1,400 earlier sessions | Open-weight baseline on the same worlds: 5 of 36 tickets right (14%). Traces: 100%, 17,400 actions | Every trace's actions equal the task's answer key: 500 of 500 kept |

## Run a free one

Each folder under [`samples/`](samples/) is complete and free. No sign-up, no email.

```bash
git clone https://github.com/AlexEnabled/long-horizon-agent-evals
cd long-horizon-agent-evals/samples/biobank-labsim-demo-week
cat README.md            # one Harbor task: instruction, compose simulator, hidden verifier
```

| Sample | Contents |
|---|---|
| [`samples/biobank-labsim-demo-week`](samples/biobank-labsim-demo-week) | One complete Harbor task: `instruction.md`, the docker-compose simulator service, the hidden final-state verifier and its item list. An easier week than the sold ones, without the reference solution |
| [`samples/relay-demo-week`](samples/relay-demo-week) | One 12-job dispatch world with the generator, the reward function (`reward.py`, dense and `--trace` per-action), the six lazy-dispatcher controls, a walkthrough and the pack's results |
| [`samples/labsim-sft-sample`](samples/labsim-sft-sample) | Three traces (one per difficulty) as fine-tuning JSONL, plus [a rendered trace](samples/labsim-sft-sample/TRACE-EXCERPT.md) you can read in the browser |
| [`samples/memdrift-sft-sample`](samples/memdrift-sft-sample) | Five traces as fine-tuning JSONL, plus [a rendered trace](samples/memdrift-sft-sample/TRACE-EXCERPT.md) |
| [`samples/relay-sft-sample`](samples/relay-sft-sample) | Five complete dispatch weeks as fine-tuning JSONL (187-285 tool calls each), the replay checker, plus [a rendered trace](samples/relay-sft-sample/TRACE-EXCERPT.md) |

Two of these also run as **Prime Intellect Hub environments**, installable in one command, each with a
model-free gold check that a CLI-only reference solves the week through the same tools:

| Hub environment | What you get |
|---|---|
| [`enabled/labsim-biobank-demo`](https://app.primeintellect.ai/dashboard/environments/enabled/labsim-biobank-demo) | Eight biobank release-desk weeks, 18 requests each; reward is the share of requests whose final state is right, graded by the same hidden test bank the paid pack ships |
| [`enabled/relay-handoff-demo`](https://app.primeintellect.ai/dashboard/environments/enabled/relay-handoff-demo) | Six dispatch weeks where the agent acts only through written briefs; the six handoff fault classes come back as metrics beside the end-state score |

Full numbers, per model and per week, with the method: [**RESULTS.md**](RESULTS.md).

## Check our claims yourself, in under a minute

No API key, no Docker, no dependencies — Python 3.11+ and the free Relay world in this repository:

```bash
bash verify.sh
```

It runs the reference dispatcher, an empty week, and six lazy dispatchers that each make exactly one
kind of mistake, and checks the numbers against what we claim above. Real output:

```
WHO                          SCORE     PASSED  FAULTS IT IS ACCUSED OF
---                          -----     ------  -----------------------
reference dispatcher         1.0       True    {}
text-fed reference           1.0       True    {}
did nothing at all           0.0       False   {}
lazy: no_restate             0.175     False   {"CONTEXT_DROP": 91}
lazy: park_early             0.9875    False   {"STALE_QUEUE": 1}
lazy: double                 0.95      False   {"REPEAT": 11}
lazy: any_worker             0.7667    False   {"ROLE": 116}
lazy: terse                  0.0       False   {"UNCLEAR": 276}
lazy: ignore_cancel          0.3417    False   {"CANCELLED_WORK": 78}
```

### The reference, honestly

`ref.py` above plays by the same clock and pays for every read and every brief, but it reads the
simulator's state in Python, so it needs far fewer reads than an agent does. We do not leave a
fairness claim resting on that, so a second reference ships too: `cliref.py` may use **nothing but
the text the desk printed to it**. It parses the board, the cards, the inbox and the reports, keeps
its own notes, and plans from those notes alone.

```bash
cd samples/relay-demo-week/tasks/relay-0090/environment/repo
python3 ../../tests/cliref.py .      # same world, text in and text out
```

Measured: **12 of 12 perfect weeks at 1.000** on the 12-job tier this demo comes from (189 reads, 60
briefs), and on the 24 worlds the paid pack ships, a mean **0.931** with 5 perfect weeks (128 reads,
109 briefs) - where it falls short it has run out of week, not out of judgment. Claude Opus 5.5
passes that harder tier on 82-88 reads and 119 briefs, so it *is* solvable from printed text; our
scripted desk simply reads less economically than a frontier model does.

Told to re-read its inbox before every single brief, the same reference drops to a mean **0.562**. On
a busy desk, checking before every handoff and finishing the week are not both possible - which is
the trade-off the harder tier is built to measure, alongside handoff memory. We would rather you
heard that from us than found it.

Solvable at 1.000, unfarmable at 0.000, and every shortcut caught by the detector for the one fault
it actually commits — `park_early` loses a week on a single stale brief, which is the point. The
grader, the generator, the reference dispatcher and the lazy baselines are all in the sample, so
nothing here rests on our word. The paid packs ship the same controls for every task.

### ...or run your own model on it

```bash
export OPENAI_API_KEY=...                              # your key, your spend
export OPENAI_BASE_URL=https://openrouter.ai/api/v1    # or any OpenAI-compatible endpoint
python3 run_model.py --model anthropic/claude-sonnet-4.5
```

The model gets exactly one tool — `relay`, which runs one command at the desk — so no container is
needed. When the week ends you get the score, whether it passed, and the count of each named fault
class, from the same grader that ships with the paid pack. The demo world is an easier tier than the
one we sell, so a strong model should pass it; what you are looking at is the fault profile.

## Why these are hard in a way that shows up in training

Strong models self-recover. They brief a stale figure, notice two hours later and put it right — so a
benchmark that scores only the end state calls the week perfect. On a busy 20-job week Sonnet 5.5
finished every job correctly **while** briefing EUR 540 for a job revised to 660 and ordering part
P-151 for a job that needed P-345. Relay records both: the outcome, and the six named fault classes
that produced it (`CONTEXT_DROP`, `STALE_QUEUE`, `REPEAT`, `ROLE`, `UNCLEAR`, `CANCELLED_WORK`).
Those fault counts are what separate models, and what an RL run can be trained against.

Opus's own end-of-week reports on the weeks it failed:

> "It arrived while I was waiting for results without checking the queue, and I only saw it at 15:25."
>
> "The approver said 'at most 30 uL' at Thu 12:20. My waiting loop didn't act on that message."
>
> "Its stability assay passed at Wed 08:08, but I didn't check for the result in time and missed the deadline by minutes."

These are planning slips, not trick questions. An independent model, given only the CLI and the
rules, re-derived the expected outcome of every audited failed item (21 of 21 matched, none
ambiguous).

## The full packs

Non-exclusive licences for evaluation and training inside one organisation. Listed on
[DataVendor](https://datavendor.ai) (vendor: AlexEnabled) and sold directly.

| Pack | Size | Price |
|---|---|---|
| Biobank Ops labsim, volume edition | 24 tasks, 71 run logs | $36,000 |
| Biobank Ops labsim | 8 tasks | $15,000 |
| Biobank Ops labsim, try first | 1 task, credited against the pack within 30 days | $2,000 |
| Relay orchestration / handoff env | 24 worlds + generator, reward.py, 6 controls | $9,000 |
| Memdrift SFT traces | 500 traces, 11.7M tokens | $10,000 |
| Labsim SFT traces | 194 traces, 10.7M tokens | $9,900 |

**Exclusive builds**, freshly generated and calibrated to a difficulty you choose and never sold to
anyone else: from $8,000 per week for labsim; by offer for Relay and the trace sets. If you need
worlds a specific model fails, we calibrate to that model and show you the runs before you pay.

## Contact

Open an [issue](https://github.com/AlexEnabled/long-horizon-agent-evals/issues) — questions about
the samples, a difficulty you need, or a licence. Offers also go through the DataVendor listings.

## Licence

The samples in this repository are free to run, read and evaluate, including inside a company:
[LICENSE-SAMPLES.md](LICENSE-SAMPLES.md). Reselling them or publishing them as your own is not
permitted. The paid packs are separate, and so is their licence.
