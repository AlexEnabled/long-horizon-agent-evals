# Free demo week (sample)

One complete labsim week, an easier week than the paid ones. It is NOT part of the paid
packs and was not used for model measurements. Run your own agent on it with Harbor (compose-capable provider):

    harbor run -p labsim-9001 -a claude-code -m <model> -e docker

Measured on the paid 8-week pack (Claude Code agents, fresh environment per run):

| model | weeks passed | request items wrong |
|---|---|---|
| opus | 0/19 | 50/515 (10%) |
| sonnet | 3/20 | 96/536 (18%) |

A reference solution scores 100% on every week; doing nothing and shortcut strategies score 0.
Every audited failure was re-derived independently and matched the grader. Full results and run logs ship in the pack.
