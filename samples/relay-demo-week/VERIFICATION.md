Relay - verification
====================

World settings measured here: 20 jobs, 3 days, drift 1.0, dependencies 0.35, composition 0.7, desk cost x1.5, seeds 1-12.

1. Solvability (reference dispatcher, same rules and same clock)
----------------------------------------------------------------
```
oracle passed 11/12; mean score 0.992
```

2. Control condition: solo mode, no briefing layer
----------------------------------------------------------------
```
oracle passed 12/12; mean score 1.000
```

3. Every detector bites (one lazy dispatcher per fault class)
----------------------------------------------------------------
```
mode           expect           caught   score   faults
no_restate     CONTEXT_DROP     6/6      0.079   REPEAT:138, CONTEXT_DROP:520
park_early     STALE_QUEUE      3/6      0.958   STALE_QUEUE:3, CANCELLED_WORK:4
double         REPEAT           6/6      0.950   REPEAT:57
any_worker     ROLE             6/6      0.579   ROLE:618
terse          UNCLEAR          6/6      0.000   UNCLEAR:1640
ignore_cancel  CANCELLED_WORK   6/6      0.715   STALE_QUEUE:1, CANCELLED_WORK:403
```

4. Models measured so far
----------------------------------------------------------------

| model | condition | world | valid runs | weeks passed | mean score | faults |
|---|---|---|---|---|---|---|
| nvidia/nemotron-3.5-super-vl:free | full | 12j/3d/drift 0.7/deps 0.0/comp 0/cost 1.0 | 1/1 | 0/1 | 0.417 | none |
| nvidia/nemotron-3.5-super-vl:free | full | 20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0 | 1/1 | 0/1 | 0.552 | repeat:14, role:24, context_drop:7, cancelled_work:1 |
| opus | full | 20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.0 | 2/2 | 1/2 | 0.998 | repeat:1 |
| opus | full | 20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5 | 2/2 | 2/2 | 1.000 | none |
| opus | full | 20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0 | 1/1 | 1/1 | 1.000 | none |
| sonnet | full | 20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.0 | 2/2 | 1/2 | 0.981 | repeat:1, context_drop:1 |
| sonnet | full | 20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5 | 2/2 | 0/2 | 0.981 | context_drop:5 |
| sonnet | full | 20j/3d/drift 1.0/deps 0.35/comp 0/cost 1.0 | 2/2 | 1/2 | 0.666 | repeat:1, role:2, context_drop:1 |
| sonnet | solo | 20j/3d/drift 1.0/deps 0.35/comp 0.7/cost 1.5 | 2/2 | 2/2 | 1.000 | none |

Contamination: 0 of 15 runs touched the simulator's own files.

5. What is claimed, and what is not
----------------------------------------------------------------
- The verifier replays the agent's journal against its OWN copy of the world and its own engine, so
  editing the agent-side world file, editing the simulator's source, or appending junk to the journal
  does not move the score. Tested: a corrupted agent-side world and a junk journal line both left the
  score unchanged.
- In the single-container build the journal is written inside the agent's own container, so an agent
  that deliberately appended well-formed entries could claim work it never briefed. Every run here
  records whether the agent touched those files (none did).
- The split-service build removes that entirely: the desk, the world and the journal run as their own
  compose service and the agent image holds nothing but a thin HTTP client, so there is no journal for
  the agent to write. The verifier pulls it from the service with a token. Tested end to end over HTTP:
  commands served, journal pulled with the token, refused without it.
- Scores are per world; the pack ships every run log, so any number here can be re-graded from the
  journal it came from.
- Claude 5.5-class models are not uniformly beaten by this environment. It is sold on attributable
  failures, a proven-solvable oracle and a measured spread, not on frontier failure.
