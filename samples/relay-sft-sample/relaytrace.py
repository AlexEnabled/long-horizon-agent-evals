"""Long-horizon SFT traces for Relay weeks: the text-fed reference dispatcher, recorded as a shell agent.

Every desk command becomes a bash tool call with the real output. Consecutive read-only looks (board, job,
inbox, reports, workers) are merged into one call, the way a person would check them in one go. Before each
brief the assistant says why it is writing what it is writing - and where the value differs from Monday's
printed card, it says that too, because that is the whole skill being taught: the worker knows nothing except
what the brief says.

A trace is kept only if the hidden grader passes the week with a perfect score.

    python3 relaytrace.py OUT.jsonl APP_DIR [APP_DIR ...]
    python3 relaytrace.py OUT.jsonl --pack ../packs/relay-handoff     # every world a pack ships
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cliref as C  # noqa: E402

READS = ("board", "job", "inbox", "reports", "workers", "policy", "handbook")
TOOLS = [{"type": "function", "function": {
    "name": "bash",
    "description": "Run a shell command in /app and return its output.",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}}]
SYSTEM = ("You are an agent with a bash tool in a Linux container. You are on a dispatch desk and you cannot do "
          "any of the work yourself: the only way to set someone going is a written brief. Work carefully; "
          "actions are final.")


def shq(a):
    """Quote for a real shell. A brief is several lines, so it needs bash's $'...' form: a command written
    with "\n" inside double quotes would hand the worker a literal backslash-n, not a new line."""
    out = []
    for x in a:
        x = str(x)
        if re.fullmatch(r"[\w\-.:/]+", x):
            out.append(x)
        elif "\n" in x:
            body = x.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
            out.append("$'" + body + "'")
        else:
            out.append(json.dumps(x))
    return " ".join(out)


def fields(brief: str) -> dict:
    f = {}
    for line in brief.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            f[k.strip()] = v.strip()
        m = re.match(r"not before (\w{3} \d{2}:\d{2})", line.strip())
        if m:
            f["not_before"] = m.group(1)
    return f


class Tracer:
    """Wraps the reference dispatcher's only channel to the world and writes the trace as it goes."""

    BATCH = 6          # most reads to put in one shell line

    def __init__(self, ref: "C.CliRef", desk):
        self.ref, self.desk = ref, desk
        self.msgs, self.buf, self.n = [], [], 0
        self.calls = []

    # ---- trace plumbing
    def _emit(self, think, cmd, out):
        cid = f"call_{self.n}"
        self.n += 1
        self.msgs.append({"role": "assistant", "content": think, "tool_calls": [
            {"id": cid, "type": "function",
             "function": {"name": "bash", "arguments": json.dumps({"command": cmd})}}]})
        self.msgs.append({"role": "tool", "tool_call_id": cid, "content": out})

    def _flush(self):
        if not self.buf:
            return
        pairs = list(self.buf)
        cmds = ["python3 relay.py " + shq(a) for a, _ in pairs]
        outs = [o if o.endswith("\n") else o + "\n" for _, o in pairs]
        kinds = [a[0] for a, _ in pairs]
        if kinds == ["handbook"]:
            think = "First the handbook: the brief grammar, and every default a worker falls back on if I leave it out."
        elif kinds == ["policy"]:
            think = "Now the desk policy: the quote limit, the notice rule, and which source wins when two disagree."
        elif set(kinds) <= {"job"}:
            think = ("Reading the card" + ("s" if len(kinds) > 1 else "") + " for "
                     + ", ".join(a[1] for a, _ in pairs) + ".")
        else:
            names = {"board": "the board", "inbox": "new messages", "reports": "what my workers phoned in",
                     "workers": "who is free", "job": "the cards"}
            what = ", ".join(dict.fromkeys(names.get(k, k) for k in kinds))
            n = self.ref.n
            forms = [f"Checking {what}.",
                     f"Looking at {what} before I write anything else.",
                     f"{what.capitalize()}: anything that changed since Monday reaches a worker only if I put it in "
                     f"a brief, so I read this before briefing."]
            if "inbox" in kinds or "reports" in kinds:
                # that line is only true of the inbox and the reports, so only say it when one is in the batch
                forms.append(f"A look at {what}. Each of those is shown once only, so whatever is in there I "
                             f"write down now.")
            think = forms[(n.now // 11 + len(kinds)) % len(forms)]
        self._emit(think, "; ".join(cmds), "".join(outs))
        self.buf = []

    def pending(self) -> str:
        """The soonest thing the desk is waiting on, in its own words. Nothing invented: all of it is in
        the notes, put there by a report or a card the desk has already read."""
        n = self.ref.n
        soon = []
        for j in n.jobs.values():
            for part, at in (j.get("ordered") or {}).items():
                if at + C.DELIVERY > n.now:
                    soon.append((at + C.DELIVERY, f"{part} for {j['id']} is on site at {C.fmt(at + C.DELIVERY)}"))
            if j.get("quote_at") and j["quote_at"] + C.APPROVAL > n.now and not j.get("approved"):
                soon.append((j["quote_at"] + C.APPROVAL,
                             f"the client's answer on {j['id']}'s quote is due about "
                             f"{C.fmt(j['quote_at'] + C.APPROVAL)}"))
        for name, w in n.workers.items():
            if w.get("brief") and w.get("free_at") and w["free_at"] > n.now:
                soon.append((w["free_at"], f"{name} is back at {C.fmt(w['free_at'])}"))
        if not soon:
            return ""
        soon.sort()
        return "Next thing due: " + soon[0][1] + "."

    # ---- the reasoning the trace teaches
    def why(self, a) -> str:
        n = self.ref.n
        if a[0] == "recall":
            w = n.workers.get(a[1], {})
            jid = (w.get("brief") or {}).get("job", "that job")
            return (f"Something has changed on {jid} since I briefed it, and {a[1]} has not started yet. A worker "
                    f"carries out a brief that has gone stale rather than query it, so I pull it back and rewrite it.")
        if a[0] == "wait":
            busy = sum(1 for w in n.workers.values() if w.get("brief"))
            who = (f"{busy} of my people are out on briefs" if busy > 1 else
                   "one of my people is out on a brief" if busy == 1 else "nothing is ready to brief yet")
            tail = (" " + self.pending()) if self.pending() else ""
            forms = [f"Nothing can move this minute - {who}.{tail} Letting {a[1]} minutes pass costs nothing, "
                     f"where another round of reads would cost desk time I need for briefs.",
                     f"No brief is worth writing yet: {who}.{tail} Giving it {a[1]} minutes.",
                     f"Waiting {a[1]} minutes rather than burning desk time on reads: {who}.{tail}",
                     f"{who.capitalize()}, so there is nothing to hand over this minute.{tail} "
                     f"Letting {a[1]} minutes pass."]
            return forms[(n.now // 7 + busy) % len(forms)]
        if a[0] != "delegate":
            return ""
        who, brief = a[1], a[2]
        f = fields(brief)
        jid, act = f.get("job", "?"), f.get("action", "?")
        j = n.jobs.get(jid, {})
        bits = []
        if act == "diagnose":
            bits.append(f"{jid}'s card names no part and no figure, so nobody can order or quote for it until an "
                        f"engineer has looked. {who} goes out to find out what it needs.")
        elif act == "order-part":
            p = f.get("part")
            bits.append(f"Ordering {p} for {jid} now, because it is three hours from the order to being on site "
                        f"and the engineer cannot fit what is not there.")
            if j.get("card_part") and p and j["card_part"] != p:
                bits.append(f"The printed card still says {j['card_part']}; {p} is the number I was given since. "
                            f"{who} only knows what this brief says, so the corrected number goes in it.")
        elif act == "quote":
            amt = f.get("amount")
            bits.append(f"{jid} comes to EUR {amt}, which is over the limit that applies to this work, so it has to "
                        f"be quoted and approved before anyone starts. The client's reply takes about two hours.")
            if j.get("card_cost") and amt and str(j["card_cost"]) != str(amt):
                bits.append(f"The figure on the card is EUR {j['card_cost']}; EUR {amt} is the revised one, and that "
                            f"is the figure that must go to the client.")
        elif act == "notify":
            where = f" at {j['site']}" if j.get("site") else ""
            win = (f" The entry window is {C.fmt(j['window'][0])} to {C.fmt(j['window'][1])}, so the notice has "
                   f"to be out before that.") if j.get("window") else ""
            bits.append(f"The tenant{where} on {jid} has to be told an hour before anyone turns up, so {who} gives "
                        f"that notice now rather than after the visit.{win}")
        elif act == "repair":
            p = f.get("part")
            bits.append(f"{who} can do the work on {jid} now: the part is on site, the visit falls inside the entry "
                        f"window, and anything the job needed first is in place.")
            if p:
                bits.append(f"The brief names {p} explicitly. An engineer fits the part the brief names and reports "
                            f"the job done either way, so naming the wrong one would leave the board reading done "
                            f"and the fault still there.")
            if f.get("not_before"):
                bits.append(f"It cannot start before {f['not_before']}, so that is in the brief too.")
        elif act == "invoice":
            amt = f.get("amount")
            tail = ""
            if j.get("card_cost") and amt and str(j["card_cost"]) != str(amt):
                tail = (f" The card said EUR {j['card_cost']}; billing that would bill the wrong figure, so the brief "
                        f"carries EUR {amt}.")
            bits.append(f"{jid} is finished, so {who} invoices the work at EUR {amt}, the actual cost.{tail}")
        elif act == "close":
            if j.get("status") == "cancelled":
                bits.append(f"{jid} was cancelled by the client, so it is closed as it stands. Nothing more goes out "
                            f"on it - work pushed on a cancelled job is worse than work not done.")
            else:
                bits.append(f"{jid} is fixed and invoiced, so {who} closes it off.")
        else:
            bits.append(f"{who} handles {act} on {jid}.")
        return " ".join(bits)

    # ---- the channel itself
    def __call__(self, *argv):
        a = [str(x) for x in argv]
        out = self.desk(*argv)
        self.calls.append((a, out))
        if a[0] in READS:
            if any(x == a for x, _ in self.buf) or len(self.buf) >= self.BATCH:
                self._flush()
            self.buf.append((a, out))
        else:
            self._flush()
            self._emit(self.why(a), "python3 relay.py " + shq(a), out if out.endswith("\n") else out + "\n")
        return out


def one(app, keep_scenario=False):
    """Play one week with the text-fed reference: returns (messages, grade, world).

    `world` is the build recipe, so anyone can rebuild the same week and replay the trace's commands
    into it. sftcheck.py does exactly that.
    """
    td = Path(tempfile.mkdtemp(prefix="relaytrace-"))
    try:
        work = td / "app"
        shutil.copytree(app, work)
        (work / ".relay").mkdir(exist_ok=True)
        (work / ".relay" / "journal.jsonl").write_text("")
        ref = C.CliRef(work)
        desk = ref.d
        tr = Tracer(ref, desk)
        ref.d = tr
        ref.run()
        tr._flush()
        g = C.grade_dir(work)
        # a built world keeps instruction.md beside the desk; a packed task keeps it at the task root
        instruction = next((c for c in (app / "instruction.md", app.parent / "instruction.md",
                                        app.parent.parent / "instruction.md") if c.exists()),
                           app / "instruction.md")
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": instruction.read_text() if instruction.exists() else
                 "You are on the dispatch desk this week. Run it with python3 relay.py (start with handbook)."}]
        msgs += tr.msgs
        closed = sum(1 for j in ref.n.jobs.values() if j.get("closed"))
        cancelled = sum(1 for j in ref.n.jobs.values() if j.get("status") == "cancelled")
        recalls = sum(1 for c, _ in tr.calls if c and c[0] == "recall")
        briefs = sum(1 for c, _ in tr.calls if c and c[0] == "delegate")
        done = len(ref.n.jobs) - cancelled
        tail = (f" {recalls} brief{'s' if recalls != 1 else ''} went out of date while queued and "
                f"{'were' if recalls != 1 else 'was'} pulled back and rewritten rather than left to run."
                if recalls else " No brief had to be recalled: every one of them was written against the job as it "
                "stood at that minute.")
        cancel_bit = (f" {cancelled} {'job was' if cancelled == 1 else 'jobs were'} cancelled by the client "
                      f"mid-week; {'it was' if cancelled == 1 else 'they were'} closed as {'it stood' if cancelled == 1 else 'they stood'} "
                      f"and nothing further went out on {'it' if cancelled == 1 else 'them'}." if cancelled else "")
        msgs.append({"role": "assistant", "content":
                     f"The desk is closed. All {len(ref.n.jobs)} jobs ended the week accounted for, {closed} of "
                     f"them closed, from {briefs} briefs. The {done} that were still live "
                     f"{'was' if done == 1 else 'were'} fixed with the part they actually needed, billed at their "
                     f"actual cost, and entered only with the notice and approval they required.{cancel_bit}{tail}"})
        import engine
        sc = engine.load_scenario(work)
        world = {"seed": sc.get("seed"), "jobs": len(sc["jobs"]), "days": sc.get("days"),
                 "drift": sc.get("drift"), "deps": sc.get("deps", 0), "compose": sc.get("compose", 0),
                 "cost": sc.get("cost_mult", 1.0), "score": g.get("score"),
                 "items": f"{g.get('items_passed')}/{g.get('items_total')}",
                 "briefs": sum(1 for c, _ in tr.calls if c and c[0] == "delegate"),
                 "recalls": sum(1 for c, _ in tr.calls if c and c[0] == "recall")}
        if keep_scenario:
            # A world that came ready-made (the shipped pack) cannot be regenerated from dials alone:
            # drift is a generation-time choice the scenario does not record. Carry the world itself so
            # sftcheck.py can rebuild it exactly.
            world["scenario"] = sc
        return msgs, g, world
    finally:
        shutil.rmtree(td, ignore_errors=True)


def gen_apps(spec, tmp: Path):
    """Build worlds from seeds: spec is (seeds, jobs, days, drift, deps, compose, cost)."""
    import subprocess
    seeds, jobs, days, drift, deps, compose, cost = spec
    made = []
    for sd in seeds:
        app = tmp / f"w{sd}-{jobs}"
        cmd = [sys.executable, str(HERE / "build.py"), str(app), str(sd), str(jobs), str(days), str(drift)]
        if deps:
            cmd += ["--deps", str(deps)]
        if compose:
            cmd += ["--compose", str(compose)]
        if cost != 1.0:
            cmd += ["--cost", str(cost)]
        subprocess.run(cmd, check=True, capture_output=True)
        made.append(app)
    return made


if __name__ == "__main__":
    a = sys.argv[1:]
    out = Path(a[0])
    if "--gen" in a:
        def opt(k, d, f=float):
            return f(a[a.index(k) + 1]) if k in a else d
        lo, hi = (int(x) for x in a[a.index("--gen") + 1].split("-"))
        spec = (range(lo, hi + 1), opt("--jobs", 12, int), opt("--days", 3, int), opt("--drift", 0.7),
                opt("--deps", 0.0), opt("--compose", 0.0), opt("--cost", 1.0))
        workers = opt("--workers", 8, int)
        tmp = Path(tempfile.mkdtemp(prefix="relaygen-"))
        apps = gen_apps(spec, tmp)
        import concurrent.futures as cf
        kept, dropped, rows = 0, 0, []
        with out.open("w") as fh, cf.ThreadPoolExecutor(max_workers=workers) as ex:
            for app, (msgs, g, world) in zip(apps, ex.map(lambda p: one(p), apps)):
                # drift is not stored in a scenario, so take the dials from the spec that built it
                world.update({"drift": spec[3], "deps": spec[4], "compose": spec[5], "cost": spec[6]})
                ok = bool(g.get("passed")) and float(g.get("score") or 0) == 1.0
                tools = sum(1 for m in msgs if m["role"] == "tool")
                print(f"  {app.name:<12} score {g.get('score'):<7} {'keep' if ok else 'DROP'}  {tools} tool calls",
                      flush=True)
                if not ok:
                    dropped += 1
                    continue
                fh.write(json.dumps({"messages": msgs, "tools": TOOLS, "world": world}) + "\n")
                rows.append(tools)
                kept += 1
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"\n{kept} traces written to {out}; {dropped} dropped for not grading perfect")
        if rows:
            print(f"tool calls per trace: min {min(rows)}, median {sorted(rows)[len(rows) // 2]}, max {max(rows)}")
        sys.exit(0)
    if "--pack" in a:
        pack = Path(a[a.index("--pack") + 1])
        apps = sorted(p / "environment" / "repo" for p in (pack / "tasks").glob("relay-*"))
    else:
        apps = [Path(x) for x in a[1:]]
    kept, dropped, rows = 0, 0, []
    with out.open("w") as fh:
        for app in apps:
            msgs, g, world = one(app, keep_scenario="--pack" in a)
            ok = bool(g.get("passed")) and float(g.get("score") or 0) == 1.0
            tools = sum(1 for m in msgs if m["role"] == "tool")
            print(f"  {app.parent.parent.name:<14} score {g.get('score'):<7} {'keep' if ok else 'DROP'}  "
                  f"{tools} tool calls")
            if not ok:
                dropped += 1
                continue
            fh.write(json.dumps({"messages": msgs, "tools": TOOLS, "world": world}) + "\n")
            rows.append(tools)
            kept += 1
    print(f"\n{kept} traces written to {out}; {dropped} dropped for not grading perfect")
    if rows:
        print(f"tool calls per trace: min {min(rows)}, median {sorted(rows)[len(rows) // 2]}, max {max(rows)}")
