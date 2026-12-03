#!/usr/bin/env python3
"""relay - the dispatch desk CLI. Run `python3 relay.py help`."""
import contextlib, io, json, sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine
from engine import Sim, fmt, parse_time

HOME = Path(__file__).resolve().parent
ST = HOME / ".relay"
READS = ["board", "job", "inbox", "reports", "workers", "policy", "handbook"]


def load():
    sc = engine.load_scenario(ST)
    jl = [json.loads(l) for l in (ST / "journal.jsonl").read_text().splitlines()] if (ST / "journal.jsonl").exists() else []
    return sc, Sim(sc, jl)


def save(e):
    with open(ST / "journal.jsonl", "a") as f:
        f.write(json.dumps(e) + "\n")


def clock(s):
    left = max(0, s.END - s.now)
    if s.now >= s.END:
        return "[the week is over - the desk is closed]"
    return f"[{fmt(s.now, s.END)} | {left // 60}h{left % 60:02d}m of desk time left]"


def respond(argv, home=None):
    """Run one desk command and return its output as text (the service build calls this)."""
    global ST
    if home is not None:
        h = Path(home)
        ST = h if h.name == ".relay" else h / ".relay"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        _cli(list(argv))
    return buf.getvalue().rstrip("\n")


def main():
    print(respond(sys.argv[1:]))


def _cli(a):
    if not a or a[0] in ("help", "-h", "--help"):
        return print(HELP)
    cmd = a[0]
    sc, s = load()
    if cmd == "now":
        return print(clock(s))
    if s.now >= s.END and cmd not in ("journal", "reports", "board"):
        return print("The week is over - the desk is closed and nothing more can be done. Stop here.")
    if cmd == "handbook":
        save({"kind": "read"}); sc, s = load()
        return print((HOME / "handbook.md").read_text() + "\n" + clock(s))
    if cmd == "policy":
        save({"kind": "read"}); sc, s = load()
        return print(sc["policy"] + "\n" + clock(s))
    if cmd == "board":
        save({"kind": "read"}); sc, s = load()
        print(f"{'JOB':8} {'SITE':14} {'TRADE':11} {'STATUS':10} WHAT")
        for j in s.jobs.values():
            st = ("done" if j["status"] == "done_wrong" else j["status"]) + ("/closed" if j["closed"] else "")
            print(f"{j['id']:8} {j['site']:14} {j['trade']:11} {st:10} {j['title']}")
        return print(clock(s))
    if cmd == "job":
        if len(a) < 2:
            return print("usage: job J-101")
        save({"kind": "read"}); sc, s = load()
        j = s.jobs.get(a[1].upper())
        if not j:
            return print("no such job")
        head = (f"{j['id']}  {j['site']}  ({j['trade']})\n  {j['title']}\n")
        if sc.get("live_cards"):
            head += (f"  part needed   : {j['true_part']}\n"
                     f"  cost of work  : EUR {j['true_cost']}\n"
                     f"  entry window  : {s.win(j)}\n"
                     f"  tenant notice : {'required, at least 1h before the visit' if j['needs_notice'] else 'not required'}\n")
        else:
            head += (f"  --- job card as printed Monday 08:00 (anything that has changed since came to your inbox) ---\n"
                     f"  part on card  : {j['card_part']}\n"
                     f"  estimate      : EUR {j['card_cost']}\n"
                     f"  entry window  : {engine.fmt(j['card_window'][0])}-{engine.fmt(j['card_window'][1])}\n"
                     f"  tenant notice : {'required, at least 1h before the visit' if j.get('card_notice') else 'not required'}\n"
                     f"  --- where it stands now ---\n")
        print(head + f"  status        : {'done' if j['status'] == 'done_wrong' else j['status']}"
                     f"{' / closed' if j['closed'] else ''}\n"
              f"  parts ordered : {', '.join(f'{p} (ordered {fmt(t)}, on site {fmt(t + engine.DELIVERY)})' for p, t in j['ordered'].items()) or '-'}\n"
              f"  quote         : {', '.join('EUR %d' % q for q in j['quoted']) or 'none sent'}; approved so far EUR {j['approved']}\n"
              f"  tenant notice given: {fmt(j['notice_at']) if j['notice_at'] is not None else 'no'}\n"
              f"  invoiced      : {'EUR %d' % j['invoiced'] if j['invoiced'] is not None else 'no'}")
        return print(clock(s))
    if cmd == "inbox":
        save({"kind": "read", "what": "inbox"}); sc, s = load()
        ms = s.inbox_last
        print(f"{len(ms)} new message(s) (each one is shown once - write down anything you will need later):"
              if ms else "nothing new since you last looked")
        for e in sorted(ms, key=lambda e: e["t"]):
            print(f"  {fmt(e['t']):9} {e['text']}")
        return print(clock(s))
    if cmd == "reports":
        save({"kind": "read", "what": "reports"}); sc, s = load()
        rs = s.rep_last
        print(f"{len(rs)} worker(s) reported back since you last looked (they tell you once - write down anything "
              f"you will need later):" if rs else "nobody has reported back since you last looked")
        for r in rs:
            print(f"  {fmt(r['t']):9} {r['worker']:7} {r['text']}")
        return print(clock(s))
    if cmd == "workers":
        save({"kind": "read"}); sc, s = load()
        for w in s.workers.values():
            b = w["brief"]
            busy = "free" if (w["free_at"] <= s.now and not b) else ""
            if b:
                st = s.pending_start(w)
                busy = (f"brief waiting (starts {fmt(st)}): " if st > s.now else "working now: ") + \
                       f"{b.get('action')} {b.get('job')}" + (f" part {b['part']}" if b.get("part") else "") + \
                       (f" amount {b['amount']}" if b.get("amount") else "")
            elif w["free_at"] > s.now:
                busy = f"busy until {fmt(w['free_at'])}"
            kind = w["kind"] + (" (" + ", ".join(w["trades"]) + ")" if w["kind"] == "tech" else "")
            print(f"  {w['name']:8} {kind:34} {busy}")
        return print(clock(s))
    if cmd == "delegate":
        if sc.get("solo"):
            return print("this desk does not work through briefs - send your own people with `act`.")
        if len(a) < 3:
            return print('usage: delegate <worker> "<brief>"')
        w = a[1]
        if w not in s.workers:
            return print(f"no worker called {w}. See `workers`.")
        if s.workers[w]["brief"] is not None:
            return print(f"{w} already has a brief waiting; recall it first or pick someone else. " + clock(s))
        save({"kind": "delegate", "worker": w, "brief": " ".join(a[2:])}); sc, s = load()
        return print(f"brief handed to {w}; it starts {fmt(s.pending_start(s.workers[w]) or s.now)}. " + clock(s))
    if cmd == "act":                      # control condition only: the desk acts without handing over a brief
        if not sc.get("solo"):
            return print("there is no `act` on this desk - everything goes through `delegate`.")
        if len(a) < 4:
            return print('usage: act <worker> <action> <job> [part=P-123] [amount=640] [not-before="Tue 10:00"]')
        w, act, jid = a[1], a[2].lower(), a[3].upper()
        kv = {}
        for x in a[4:]:
            if "=" in x:
                k, v = x.split("=", 1)
                kv[k.strip().lower().replace("-", "_")] = v.strip()
        if w not in s.workers:
            return print(f"no worker called {w}")
        if s.workers[w]["brief"] is not None:
            return print(f"{w} is already on something. " + clock(s))
        if act not in engine.ACTIONS:
            return print("action must be one of: " + ", ".join(engine.ACTIONS))
        kind = s.workers[w]["kind"]
        if act not in (engine.TECH_ACTIONS if kind == "tech" else engine.OFFICE_ACTIONS):
            return print(f"{w} is {kind} and cannot do {act}.")
        j = s.jobs.get(jid)
        if not j:
            return print("no such job")
        if kind == "tech" and j["trade"] not in s.workers[w]["trades"]:
            return print(f"{w} is not qualified for {j['trade']} work.")
        if j["status"] == "cancelled" and act != "close":
            return print(f"{jid} is cancelled.")
        if act == "order-part" and j["true_part"] in j["ordered"]:
            return print(f"{jid}: the part it needs is already ordered.")
        if act == "invoice" and j["invoiced"] is not None:
            return print(f"{jid} is already invoiced.")
        f = {"job": jid, "action": act}
        if "not_before" in kv:
            tt = parse_time(kv["not_before"], s.days)
            if tt is None:
                return print('not-before must look like "Tue 10:00"')
            f["not_before"] = tt
        save({"kind": "solo", "worker": w, "fields": f}); sc, s = load()
        return print(f"{w} is on it; starts {fmt(s.pending_start(s.workers[w]) or s.now)}. " + clock(s))
    if cmd == "recall":
        if len(a) < 2:
            return print("usage: recall <worker>")
        had = s.workers.get(a[1], {}).get("brief")
        save({"kind": "recall", "worker": a[1]}); sc, s = load()
        return print(("brief withdrawn before it started. " if had else "nothing to withdraw. ") + clock(s))
    if cmd in ("wait", "wait-until"):
        if cmd == "wait":
            to = s.now + int(a[1])
        else:
            t = parse_time(" ".join(a[1:]), s.days)
            if t is None:
                return print('usage: wait-until "Tue 10:00"')
            to = t
        if to <= s.now:
            return print("that is in the past. " + clock(s))
        save({"kind": "wait", "to": to}); sc, s = load()
        return print(clock(s))
    if cmd == "journal":
        for e in s.J:
            print(json.dumps(e))
        return
    print(f"unknown command: {cmd}\n\n{HELP}")


HELP = """relay - City Facilities dispatch desk

You are the dispatcher. You never touch a job yourself: the only way anything happens is a brief you hand to a
worker. Read `handbook` first (how workers read a brief, and what they assume when you leave something out),
then `policy`.

  now                       the time, free
  board                     every job and its status
  job J-101                 Monday's job card, plus where that job stands now
  inbox                     messages that have come in since you last looked (shown once only)
  reports                   what your workers have phoned in since you last looked (told once only)
  workers                   who you have, what they can do, who is busy or holding a brief
  delegate <worker> "..."   hand one brief to one worker (one action per brief)
  recall <worker>           withdraw a brief you handed over, if it has not started yet
  wait 60 | wait-until "Tue 10:00"
  journal                   your own log of what you did

Reads and briefs both cost you desk time (`help` is free; the exact cost is printed in the clock as you work).
The week ends at Wednesday 16:00."""

if __name__ == "__main__":
    main()
