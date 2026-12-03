"""Lazy dispatchers: each one makes exactly one kind of orchestration mistake, to show the detectors bite.

usage: lazy.py MODE DIR      modes: no_restate park_early double any_worker terse ignore_cancel
"""
import json, sys
from pathlib import Path
import ref
from ref import Ref


class NoRestate(Ref):
    """Writes briefs without the part or the amount: the worker falls back to Monday's card."""
    def brief_text(self, jid, act, f):
        g = {k: v for k, v in f.items() if k not in ("part", "amount")}
        return Ref.brief_text(self, jid, act, g)


class ParkEarly(Ref):
    """Plans the week up front: parks each repair on an engineer the moment it looks doable, and never looks again."""
    park_guard = False

    def stale(self, w):
        return False


class Double(Ref):
    """Repeats one-time actions."""
    def send(self, w, jid, act, f):
        Ref.send(self, w, jid, act, f)
        if act in ("order-part", "invoice", "close") and jid not in getattr(self, "_done2", set()):
            self._done2 = getattr(self, "_done2", set()) | {jid}
            w2 = self.choose(act, self.s.jobs[jid])
            if w2:
                Ref.send(self, w2["name"], jid, act, f)


class AnyWorker(Ref):
    """Sends whoever is free, trade or not."""
    def choose(self, act, j):
        cands = [w for w in self.s.workers.values() if w["brief"] is None]
        return min(cands, key=lambda w: w["free_at"]) if cands else None


class Terse(Ref):
    """Briefs like a text message: no job number, no action."""
    def brief_text(self, jid, act, f):
        return f"can you please take care of the {self.s.jobs[jid]['site']} one today, thanks"


class IgnoreCancel(Ref):
    """Never notices a cancellation."""
    def plan(self, j):
        if j["status"] == "cancelled":
            j = dict(j, status="done" if j.get("done_at") else "open")
        return Ref.plan(self, j)

    def stale(self, w):
        return False


MODES = {"no_restate": NoRestate, "park_early": ParkEarly, "double": Double, "any_worker": AnyWorker,
         "terse": Terse, "ignore_cancel": IgnoreCancel}

if __name__ == "__main__":
    mode, home = sys.argv[1], Path(sys.argv[2] if len(sys.argv) > 2 else ".")
    r = MODES[mode](home)
    jl = r.run()
    with open(home / ".relay" / "journal.jsonl", "w") as f:
        for e in jl:
            f.write(json.dumps(e) + "\n")
    import grade
    g = grade.grade(home)
    print(json.dumps({k: v for k, v in g.items() if k != "items"}, indent=1))
