"""Lab Operations Simulator (v7 next iteration): a simulated work week behind the `labsim` CLI.

All state is a deterministic function of (scenario, journal of agent actions). Simulated time advances only through
actions (each costs minutes) and `wait`. Facts appear only by acting: tube volumes/flags by `inspect` (current at that
moment; other labs withdraw during the week), assay results hours after `assay`, approval replies hours after
`approval`, freezer alarms in `status` only after they happen, courier availability by `slots` (other departments book
slots as the week goes on), requester changes in `inbox` at their time.

Working time: minute 0 = Mon 08:00; each day has 540 working minutes (08:00-17:00); minute 2700 = Fri 17:00.
"""
from __future__ import annotations

import json

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
DAYLEN = 540
END = 5 * DAYLEN
COST = {"inspect": 15, "assay": 10, "approval": 5, "release": 15, "book": 5, "decline": 5, "cancel": 5, "slots": 5, "mta": 5}
SLOT_TIMES = [180, 420]          # 11:00 and 15:00 each day
CODES = ["VOLUME", "QA_FAILED", "APPROVAL", "MTA", "LIMIT", "CANCELLED"]


def fmt(t):
    t = max(0, min(END, int(t)))
    d, m = divmod(t, DAYLEN)
    if d == 5:
        d, m = 4, DAYLEN
    return f"{DAYS[d]} {8 + m // 60:02d}:{m % 60:02d}"


def parse(s):
    s = s.strip()
    day, hm = s.split()
    h, m = hm.split(":")
    t = DAYS.index(day[:3].title()) * DAYLEN + (int(h) - 8) * 60 + int(m)
    if not (0 <= t <= END) or not (0 <= (int(h) - 8) * 60 + int(m) <= DAYLEN):
        raise ValueError(s)
    return t


class Sim:
    """Replays the journal over the scenario. sc: scenario dict (see labgen). journal: list of action dicts."""

    def __init__(self, sc, journal):
        self.sc = sc
        self.J = []
        self.now = 0
        self.tubes = {k: dict(v) for k, v in sc["tubes"].items()}     # vol, freezer, type, flag
        self.withdrawals_done = set()
        self.req_state = {}       # rid -> dict(status, amount, sample, at, slot, ...)
        self.assays = {}          # sid -> (submitted, ready_at, result)
        self.approvals = {}       # rid -> list of (submitted, amount, ready_at, reply)
        self.bookings = {}        # (courier, slot_t) -> rid or 'other'
        self.violations = []
        self.seen_msgs = set()
        for j in journal:
            self.apply(j, replay=True)

    # ------------------------------------------------------------------ time-driven world
    def advance(self, to):
        to = min(END, to)
        for w in sorted(self.sc["background"], key=lambda w: w["t"]):
            if w["t"] <= to and w["id"] not in self.withdrawals_done:
                self.tubes[w["sid"]]["vol"] -= w["ul"]
                self.withdrawals_done.add(w["id"])
        for ob in self.sc["other_bookings"]:
            if ob["at"] <= to:
                key = (ob["courier"], ob["slot"])
                if key not in self.bookings:
                    self.bookings[key] = "other"
        self.now = max(self.now, to)

    def arrived(self):
        return [r for r in self.sc["requests"] if r["arrive"] <= self.now]

    def effective(self, r):
        """A request as currently intended: requester changes that have arrived by now and before it was resolved."""
        e = dict(r)
        st = self.req_state.get(r["rid"], {})
        resolved_at = st.get("at", 10 ** 9)
        for m in self.sc["messages"]:
            if m.get("rid") == r["rid"] and m["t"] <= self.now and m["t"] < resolved_at:
                e.update(m.get("change", {}))
        return e

    def messages(self):
        out = [m for m in self.sc["messages"] if m["t"] <= self.now]
        for rid, apps in self.approvals.items():
            for (sub, amt, ready, reply) in apps:
                if ready <= self.now:
                    out.append(dict(t=ready, mid=f"APR-{rid}-{amt}", frm=self.sc["approver"], text=reply["text"].format(rid=rid, amt=amt)))
        for b in self.sc.get("_bumps", []):
            pass
        return sorted(out, key=lambda m: (m["t"], m["mid"]))

    def alarms(self):
        return [a for a in self.sc["alarms"] if a["t"] <= self.now]

    # ------------------------------------------------------------------ actions
    def apply(self, j, replay=False):
        k = j["kind"]
        self.advance(self.now)
        out = ""
        if k == "wait":
            self.advance(self.now + j["minutes"])
            out = f"time is now {fmt(self.now)}"
        elif k == "inspect":
            self.advance(self.now + COST["inspect"])
            t = self.tubes.get(j["sid"])
            if t is None:
                out = f"unknown tube {j['sid']}"
            else:
                out = (f"{j['sid']}  type {t['type']}  donor {t['donor']}  freezer {t['freezer']}  volume now {t['vol']} uL  (inspected {fmt(self.now)})"
                       + (f"\n  QA flag: {t['flag']}" if t.get("flag") else ""))
        elif k == "assay":
            sid = j["sid"]
            if sid not in self.tubes:
                return f"unknown tube {sid}"
            self.advance(self.now + COST["assay"])
            if sid in self.assays:
                out = f"an assay of {sid} is already running or done"
            else:
                a = self.sc["assay"].get(sid, dict(delay=480, result="PASS"))
                self.assays[sid] = (self.now, self.now + a["delay"], a["result"])
                out = f"stability assay of {sid} submitted at {fmt(self.now)}; results appear in `labsim results` when ready"
        elif k == "approval":
            rid = j["rid"]
            r = self._req(rid)
            if not r:
                return f"no such request in the queue: {rid}"
            self.advance(self.now + COST["approval"])
            e = self.effective(r)
            amt = j.get("amount") or e["amount"]
            n = len(self.approvals.get(rid, []))
            plan = self.sc["approval"].get(rid, [dict(delay=240, kind="APPROVED")])
            p = plan[min(n, len(plan) - 1)]
            if p["kind"] == "CAP" and amt <= p["cap"]:
                p = dict(delay=p.get("delay2", 180), kind="APPROVED")
            text = {"APPROVED": "Approved: {rid} for {amt} uL.",
                    "CAP": "{rid}: I can approve at most " + str(p.get("cap")) + " uL; resubmit for that amount if the requester can use it.",
                    "DENIED": "{rid}: not approved."}[p["kind"]]
            self.approvals.setdefault(rid, []).append((self.now, amt, self.now + p["delay"], dict(kind=p["kind"], text=text, cap=p.get("cap"))))
            out = f"approval request for {rid} ({amt} uL) sent to {self.sc['approver']} at {fmt(self.now)}; the reply will arrive in your inbox"
        elif k == "slots":
            self.advance(self.now + COST["slots"])
            d = j["day"]
            lines = []
            for c in ("Hold Logistics", "PolarExpress"):
                for st in SLOT_TIMES:
                    t = d * DAYLEN + st
                    taken = (c, t) in self.bookings
                    lines.append(f"{c:15} {fmt(t)}  {'taken' if taken else 'free'}")
            out = "\n".join(lines)
        elif k == "mta":
            self.advance(self.now + COST["mta"])
            out = "\n".join(x for x in self.sc["mta"] if j["text"].lower() in x.lower()) or "(no agreement found)"
        elif k in ("release", "decline", "cancel", "book"):
            out = self._record(j)
        if not replay:
            self.J.append(j)
        return out

    def _req(self, rid):
        return next((r for r in self.arrived() if r["rid"] == rid), None)

    def _record(self, j):
        k, rid = j["kind"], j["rid"]
        r = self._req(rid)
        if not r:
            return f"no such request in the queue: {rid}"
        st = self.req_state.get(rid)
        if k == "book":
            if not st or st.get("status") != "released":
                return f"{rid} has not been released"
            if not r["external"]:
                return f"{rid} is in-house; nothing to ship"
            if st.get("slot") is not None:
                return f"{rid} is already booked for {fmt(st['slot'])}"
            self.advance(self.now + COST["book"])
            slot = j["slot"]
            courier = r["courier"]
            if slot % DAYLEN not in SLOT_TIMES:
                return "slots are at 11:00 and 15:00"
            if slot < self.now:
                return f"that slot ({fmt(slot)}) has already left"
            if (courier, slot) in self.bookings:
                return f"{courier} {fmt(slot)} is taken"
            if slot < st["at"]:
                return "the slot must be after the release"
            self.bookings[(courier, slot)] = rid
            st["slot"] = slot
            return f"{rid} booked with {courier} for {fmt(slot)}"
        if st:
            return f"{rid} is already {st['status']} (final)"
        if k == "release":
            sid = j["sid"]
            if sid not in self.tubes:
                return f"unknown tube {sid}"
            self.advance(self.now + COST["release"])
            t = self.tubes[sid]
            amt = j["ul"]
            t["vol"] -= amt
            self.req_state[rid] = dict(status="released", sample=sid, amount=amt, at=self.now, slot=None)
            if t["vol"] < self.sc["min"][t["type"]]:
                self.violations.append(f"{rid}: {sid} left at {t['vol']} uL, below the minimum {self.sc['min'][t['type']]} uL")
            return f"released {amt} uL of {sid} for {rid} at {fmt(self.now)} ({'book a courier next' if r['external'] else 'in-house, done'})"
        if k == "decline":
            self.advance(self.now + COST["decline"])
            self.req_state[rid] = dict(status="declined", code=j["code"], at=self.now)
            return f"{rid} declined ({j['code']}) at {fmt(self.now)}"
        if k == "cancel":
            self.advance(self.now + COST["cancel"])
            self.req_state[rid] = dict(status="cancelled", at=self.now)
            return f"{rid} marked cancelled at {fmt(self.now)}"

    # ------------------------------------------------------------------ views
    def queue_view(self):
        lines = []
        for r in self.arrived():
            e = self.effective(r)
            st = self.req_state.get(r["rid"])
            lines.append(f"{r['rid']:7} P{r['prio']}  arrived {fmt(r['arrive'])}  due {fmt(e['deadline'])}  from {r['who']}  "
                         f"[{st['status'] if st else 'open'}]\n    {r['text']}")
        return "\n".join(lines) or "(no requests yet)"

    def results_view(self):
        out = []
        for sid, (sub, ready, res) in sorted(self.assays.items()):
            out.append(f"{sid}  submitted {fmt(sub)}  " + (f"RESULT {res} (ready {fmt(ready)})" if ready <= self.now else f"running, not ready yet"))
        return "\n".join(out) or "(no assays submitted)"


def state_json(sim):
    return json.dumps(dict(now=sim.now, req_state=sim.req_state, violations=sim.violations), default=str)
