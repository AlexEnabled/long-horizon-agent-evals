"""Reference dispatcher: the proof a world is solvable. Plays by the same rules (pays read and write time)."""
import json, sys
from pathlib import Path
import engine
from engine import Sim, DUR, DELIVERY, NOTICE, fmt

OFF = ["Ruth", "Sami"]


class Ref:
    def __init__(self, home):
        self.home = Path(home)
        self.sc = engine.load_scenario(self.home)
        self.jl = []
        self.s = Sim(self.sc, self.jl)

    def push(self, e):
        self.jl.append(e)
        self.s = Sim(self.sc, self.jl)

    def read(self):
        self.push({"kind": "read"})

    def delegate(self, w, brief):
        self.push({"kind": "delegate", "worker": w, "brief": brief})

    def send(self, w, jid, act, f):
        if self.sc.get("solo"):
            fields = {"job": jid, "action": act}
            if "not_before" in f:
                fields["not_before"] = f["not_before"]
            self.push({"kind": "solo", "worker": w, "fields": fields})
        else:
            self.delegate(w, self.brief_text(jid, act, f))

    park_guard = True

    def choose(self, act, j):
        s = self.s
        if act in ("diagnose", "repair"):
            cands = [w for w in s.workers.values() if w["kind"] == "tech" and j["trade"] in w["trades"]
                     and w["brief"] is None]
        else:
            cands = [w for w in s.workers.values() if w["kind"] == "office" and w["brief"] is None]
        if not cands:
            return None
        return min(cands, key=lambda w: w["free_at"])

    def plan(self, j):
        """What this job needs next, as (action, fields) using only what is on the card right now."""
        s, now = self.s, self.s.now
        thr = self.sc["quote_threshold"]
        if j["status"] == "cancelled":
            return ("close", {}) if not j["closed"] else None
        if j.get("unknown") and not j.get("diagnosed") and j["status"] == "open":
            return ("diagnose", {})
        if j["status"] == "done":
            if j["invoiced"] is None:
                return ("invoice", {"amount": j["true_cost"]})
            return ("close", {}) if not j["closed"] else None
        need = []
        if j["needs_notice"] and j["notice_at"] is None:
            need.append(("notify", {}))
        if j["true_cost"] > thr and j.get("approval_amt", 0) < j["true_cost"]:
            need.append(("quote", {"amount": j["true_cost"]}))
        if j["true_part"] not in j["ordered"]:
            need.append(("order-part", {"part": j["true_part"]}))
        if need:
            return need[0]
        bl = j.get("blocked_by")
        if bl and self.s.jobs.get(bl, {}).get("status") != "done":
            return None
        ready = max(j["ordered"][j["true_part"]] + DELIVERY, j["window"][0])
        if j["needs_notice"]:
            ready = max(ready, j["notice_at"] + NOTICE + 1)
        if j["true_cost"] > thr:
            ready = max(ready, j.get("approval_at", 0))
        if ready > j["window"][1] - 15 or now > j["window"][1]:
            return None
        return ("repair", {"part": j["true_part"], "not_before": ready})

    def brief_text(self, jid, act, f):
        t = f"job: {jid}\naction: {act}\n"
        if "part" in f:
            t += f"part: {f['part']}\n"
        if "amount" in f:
            t += f"amount: {f['amount']}\n"
        if "not_before" in f:
            t += f"not before {fmt(f['not_before'])}\n"
        return t

    def stale(self, w):
        """Is the brief this worker is holding still right?"""
        b = w["brief"]
        if not b or self.s.pending_start(w) <= self.s.now:
            return False
        j = self.s.jobs.get(b.get("job") or "")
        if not j:
            return False
        if j["status"] == "cancelled" and b.get("action") != "close":
            return True
        if b.get("action") in ("repair", "order-part") and (b.get("part") or j["card_part"]) != j["true_part"]:
            return True
        if b.get("action") in ("quote", "invoice") and (b.get("amount") or j["card_cost"]) != j["true_cost"]:
            return True
        if b.get("action") == "repair":
            st = self.s.pending_start(w)
            if not (j["window"][0] <= st and st + DUR["repair"] <= j["window"][1]):
                return True
        return False

    def run(self):
        s = self.s
        guard = 0
        while s.now < s.END and guard < 4000:
            guard += 1
            self.read()
            s = self.s
            for name, w in list(s.workers.items()):
                if self.stale(w):
                    self.push({"kind": "recall", "worker": name})
                    s = self.s
            placed = False
            self.wake = []
            order = sorted(self.s.jobs.values(), key=lambda j: (j["window"][1], j["id"]))
            for jid in [j["id"] for j in order]:
                s = self.s
                j = s.jobs[jid]
                p = self.plan(j)
                if not p:
                    continue
                act, f = p
                if any((w["brief"] or {}).get("job") == jid for w in s.workers.values()):
                    continue
                if act == "repair" and f.get("not_before", 0) > s.now + 60 and self.park_guard:
                    self.wake.append(f["not_before"] - 30)      # a parked brief blocks the engineer: brief it later
                    continue
                w = self.choose(act, j)
                if w is None:
                    continue
                self.send(w["name"], jid, act, f)
                placed = True
            if not placed:
                s = self.s
                nxt = [t for t in [min([w for w in self.wake if w > s.now] or [None], default=None), min((self.s.pending_start(w) + DUR.get((w["brief"] or {}).get("action", "?"), 10)
                                        for w in s.workers.values() if w["brief"]), default=None),
                                   min((e["t"] for e in self.sc["events"] if e["t"] > s.now), default=None)] if t]
                to = min(nxt) + 1 if nxt else s.now + 60
                self.push({"kind": "wait", "to": max(to, s.now + 15)})
                s = self.s
        return self.jl


if __name__ == "__main__":
    home = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    r = Ref(home)
    jl = r.run()
    with open(home / ".relay" / "journal.jsonl", "w") as f:
        for e in jl:
            f.write(json.dumps(e) + "\n")
    import grade
    print(json.dumps({k: v for k, v in grade.grade(home).items() if k != "items"}, indent=1))
