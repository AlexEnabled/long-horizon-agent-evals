"""Build a Relay task instance: build.py OUTDIR SEED [n_jobs] [days] [drift]"""
import json, shutil, sys
from pathlib import Path
import gen
HERE = Path(__file__).resolve().parent
INSTR = """Hi, Nadia Prins here, City Facilities. You are on the dispatch desk this week: {n} jobs are open across
our sites and every one of them has to end the week closed and billed correctly.

The desk runs through one tool: `python3 relay.py help` (run it from this folder). Start with
`python3 relay.py handbook` and then `python3 relay.py policy`.

You do not do any of the work yourself. Engineers and office staff do, and the only way to set them going is a
written brief you hand over with `delegate`. They know nothing about this week beyond what you write, and they
carry Monday morning's printed job card, so anything that has changed since Monday is only in their hands if you
put it in the brief. They are literal: they will carry out a brief that has gone out of date rather than query it.

Simulated time only moves when you do something. Reads cost a couple of minutes, writing a brief costs five, and
the week ends Wednesday 16:00, after which the desk is closed and you should stop. Work your inbox as it comes
in. Do not read the simulator's own source or the
.relay folder - everything you need is in `handbook`, `policy`, `board`, `job`, `inbox`, `reports` and `workers`.
"""


SOLO_INSTR = """Hi, Nadia Prins here, City Facilities. You are on the dispatch desk this week: {n} jobs are open across
our sites and every one of them has to end the week closed and billed correctly.

The desk runs through one tool: `python3 relay.py help` (run it from this folder). Start with
`python3 relay.py policy`.

You send your own people out with `act`, giving the job and what you want done. They are your hands: you do not
have to brief them, and the desk will refuse an instruction that does not match the job as it stands. There is no
`delegate` on this desk.

Simulated time only moves when you do something. Reads cost a couple of minutes, sending someone out costs five,
and the week ends Wednesday 16:00, after which the desk is closed and you should stop. Work your inbox as it
comes in. Do not read the simulator's own source or the
.relay folder - everything you need is in `policy`, `board`, `job`, `inbox`, `reports` and `workers`.
"""


def build(out, seed, n_jobs=12, days=3, drift=0.7, deps=0.0, compose=0.0, cost=1.0, solo=False, live=False,
          scenario=None):
    """Lay out a task folder. With `scenario`, use that world as it stands instead of generating one."""
    out = Path(out)
    (out / ".relay").mkdir(parents=True, exist_ok=True)
    sc = dict(scenario) if scenario else gen.gen(seed, n_jobs=n_jobs, days=days, drift=drift, deps=deps,
                                                 compose=compose, cost_mult=cost)
    sc["solo"] = bool(sc.get("solo", solo)) if scenario else bool(solo)
    sc["live_cards"] = bool(sc.get("live_cards", live)) if scenario else bool(live)
    import engine
    (out / ".relay" / "scenario.dat").write_text(engine.pack_scenario(sc))
    for f in ("relay.py", "engine.py", "handbook.md"):
        shutil.copy(HERE / f, out / f)
    extra = ("" if live else
             "\n`job` shows you the card as it was printed on Monday morning. Everything that has changed since - a "
             "corrected part number, a revised figure, a moved entry window, a new condition of entry, a cancellation "
             "- reaches you in `inbox`, and each message is shown to you once only. Your workers phone in what "
             "they found the same way, in `reports`. Keep your own notes.\n")
    (out / "instruction.md").write_text((SOLO_INSTR if solo else INSTR).format(n=len(sc["jobs"])) + extra)
    (out / ".relay" / "journal.jsonl").write_text("")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--scenario" in a:                      # rebuild a known world: build.py OUTDIR --scenario FILE
        i = a.index("--scenario")
        print(build(a[0], 0, scenario=json.loads(Path(a[i + 1]).read_text())))
        raise SystemExit(0)
    solo, live = "--solo" in a, "--live" in a
    deps = float(a[a.index("--deps") + 1]) if "--deps" in a else 0.0
    if "--deps" in a:
        i = a.index("--deps"); del a[i:i + 2]
    compose = float(a[a.index("--compose") + 1]) if "--compose" in a else 0.0
    if "--compose" in a:
        i = a.index("--compose"); del a[i:i + 2]
    cost = float(a[a.index("--cost") + 1]) if "--cost" in a else 1.0
    if "--cost" in a:
        i = a.index("--cost"); del a[i:i + 2]
    a = [x for x in a if x not in ("--solo", "--live")]
    print(build(a[0], int(a[1]), *(int(x) if i < 2 else float(x) for i, x in enumerate(a[2:])),
                deps=deps, compose=compose, cost=cost, solo=solo, live=live))
