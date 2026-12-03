"""Relay: a field-service dispatch desk where the agent may never touch the work itself.

The agent is the DISPATCHER. It can read the board, the policy, the inbox and worker reports, and it can hand a
written BRIEF to a worker. Workers are literal: they do exactly what the brief says, they know nothing about this
week beyond the brief, and anything the brief leaves out falls back to a documented default. Briefs are queued and
execute later, so the world can move between writing and executing.

All state is a deterministic function of (scenario, journal of dispatcher calls).
Working time: minute 0 = Mon 08:00; 480 working minutes per day (08:00-16:00).
"""
from __future__ import annotations
import base64, json, re, zlib

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
DAYLEN = 480
ACTIONS = ["diagnose", "repair", "order-part", "quote", "notify", "invoice", "close"]
TECH_ACTIONS = ["diagnose", "repair"]
OFFICE_ACTIONS = ["order-part", "quote", "notify", "invoice", "close"]
DUR = {"diagnose": 45, "repair": 90, "order-part": 10, "quote": 15, "notify": 5, "invoice": 10, "close": 5, "?": 10}
DELIVERY = 180          # minutes from order to part on site
APPROVAL = 120          # minutes from quote to approval reply
NOTICE = 60             # tenant notice must be at least this long before the repair lands
WRITE_COST = 5          # dispatcher minutes to write one brief
READ_COST = 2           # dispatcher minutes per read command
ALIAS = {"fix": "repair", "order": "order-part", "orderpart": "order-part", "part": "order-part",
         "notice": "notify", "bill": "invoice", "invoice": "invoice", "quote": "quote", "close": "close",
         "diagnose": "diagnose", "repair": "repair", "order-part": "order-part", "notify": "notify"}


def pack_scenario(sc):
    return base64.b64encode(zlib.compress(json.dumps(sc).encode(), 9)).decode()


def load_scenario(home):
    """A world is stored packed, so the truth is not sitting in the agent's folder in plain sight."""
    from pathlib import Path
    home = Path(home)
    d = home if home.name == ".relay" else home / ".relay"
    if (d / "scenario.dat").exists():
        return json.loads(zlib.decompress(base64.b64decode((d / "scenario.dat").read_text())).decode())
    return json.loads((d / "scenario.json").read_text())


def fmt(t, end=None):
    t = max(0, int(t))
    if end is not None:
        t = min(t, end)
    d, m = divmod(t, DAYLEN)
    if end is not None and t == end:
        d, m = (end - 1) // DAYLEN, DAYLEN
    return f"{DAYS[d % 5]} {8 + m // 60:02d}:{m % 60:02d}"


def parse_time(s, days):
    m = re.search(r"(?i)\b(mon|tue|wed|thu|fri)\b", s)
    hm = re.search(r"(\d{1,2}):(\d{2})", s)
    if not hm:
        return None
    t = (int(hm.group(1)) - 8) * 60 + int(hm.group(2))
    if m:
        t += DAYS.index(m.group(1).title()) * DAYLEN
    return t


def parse_brief(text, days):
    """The documented brief grammar. Everything not stated falls back to a worker default."""
    low = " " + text.lower().replace("\n", " ") + " "
    out = {}
    j = re.search(r"job[:\s#]*(?:j[-\s]?)?(\d{3})", low)
    if j:
        out["job"] = "J-" + j.group(1)
    a = re.search(r"action[:\s]*([a-z][a-z-]*)", low)
    verb = ALIAS.get(a.group(1), None) if a else None
    if verb is None:
        for k in sorted(ALIAS, key=len, reverse=True):
            if re.search(r"\b" + re.escape(k) + r"\b", low):
                verb = ALIAS[k]
                break
    if verb:
        out["action"] = verb
    p = re.search(r"part[:\s#]*(?:p[-\s]?)?(\d{3})", low)
    if p and not re.search(r"action[:\s]*part", low):
        out["part"] = "P-" + p.group(1)
    am = re.search(r"amount[:\s]*(?:eur|euro|€|\$)?\s*(\d+)", low)
    if am:
        out["amount"] = int(am.group(1))
    nb = re.search(r"(?:not before|start after|wait until|after)[:\s]*((?:mon|tue|wed|thu|fri)?\s*\d{1,2}:\d{2})", low)
    if nb:
        out["not_before"] = parse_time(nb.group(1), days)
    return out


class Sim:
    def __init__(self, sc, journal):
        self.sc = sc
        self.read_cost = max(1, round(READ_COST * sc.get("cost_mult", 1.0)))
        self.write_cost = max(1, round(WRITE_COST * sc.get("cost_mult", 1.0)))
        self.days = sc.get("days", 3)
        self.END = self.days * DAYLEN
        self.now = 0
        self.jobs = {j["id"]: dict(j, status="open", ordered={}, quoted=[], approved=0, notice_at=None,
                                  invoiced=None, closed=False, done_at=None) for j in sc["jobs"]}
        self.workers = {w["name"]: dict(w, free_at=0, brief=None) for w in sc["workers"]}
        self.reports = []       # dicts: t, worker, text, job
        self.faults = []        # dicts: t, kind, worker, job, detail
        self.seen_events = set()
        self.inbox_cursor = -1
        self.inbox_last = []
        self.rep_cursor = -1
        self.rep_last = []
        self.J = []
        for e in journal:
            self.apply(e, replay=True)

    # ---------------------------------------------------------------- world clock
    def events_by(self, t):
        return [e for e in self.sc["events"] if e["t"] <= t]

    def apply_event(self, e):
        if e["id"] in self.seen_events:
            return
        self.seen_events.add(e["id"])
        job = self.jobs.get(e["job"])
        if job is None:
            return
        k = e["kind"]
        if k == "reschedule":
            job["window"] = list(e["window"])
        elif k == "part":
            job["true_part"] = e["part"]
        elif k in ("cost", "revise"):
            job["true_cost"] = e["cost"]
        elif k == "notice":
            job["needs_notice"] = True
        elif k == "site_rule":
            for j2 in self.jobs.values():
                if j2["site"] == e["site"] and j2["status"] == "open" and j2["window"][0] >= e["t"] + 90:
                    j2["needs_notice"] = True
        elif k == "trade_rule":
            for j2 in self.jobs.values():
                if j2["trade"] == e["trade"] and j2["window"][0] >= e["t"] + 180:
                    j2["thr"] = e["cap"]
        elif k == "cancel":
            job["status"] = "cancelled" if job["status"] == "open" else job["status"]

    def pending_start(self, w):
        b = w["brief"]
        if b is None:
            return None
        return max(w["free_at"], b["written_at"], b.get("not_before") or 0)

    def advance(self, to):
        """Run the world forward: queued briefs land, scheduled events arrive."""
        to = int(to)
        while True:
            nxt, kind, who = None, None, None
            for e in self.sc["events"]:
                if e["id"] not in self.seen_events and e["t"] <= to and (nxt is None or e["t"] < nxt):
                    nxt, kind, who = e["t"], "event", e
            for name, w in self.workers.items():
                st = self.pending_start(w)
                if st is None or st >= self.END:
                    continue
                end = st + DUR.get(w["brief"].get("action", "?"), 10)
                if end <= to and (nxt is None or end < nxt):
                    nxt, kind, who = end, "work", name
            if nxt is None:
                break
            if kind == "event":
                self.apply_event(who)
                self.tick_at(nxt)
            else:
                self.tick_at(nxt - 95)
                self.execute(who, nxt)
        self.now = max(self.now, to)

    # ---------------------------------------------------------------- workers
    def execute(self, name, t):
        w = self.workers[name]
        b = w["brief"]
        w["brief"] = None
        w["free_at"] = t
        act, jid = b.get("action"), b.get("job")
        rep = lambda text: self.reports.append({"t": t, "worker": name, "job": jid, "text": text})
        fault = lambda kind, detail: self.faults.append({"t": t, "kind": kind, "worker": name, "job": jid,
                                                         "detail": detail, "written_at": b["written_at"]})
        if act is None or jid is None or jid not in self.jobs:
            fault("UNCLEAR", f"brief had action={act} job={jid}")
            return rep("I could not tell what you wanted (I need a job id and an action). I did nothing.")
        job = self.jobs[jid]
        allowed = TECH_ACTIONS if w["kind"] == "tech" else OFFICE_ACTIONS
        if act not in allowed:
            fault("ROLE", f"{name} ({w['kind']}) cannot do {act}")
            return rep(f"{act} is not something I can do (I am {w['kind']}). I did nothing on {jid}.")
        if w["kind"] == "tech" and job["trade"] not in w["trades"]:
            fault("ROLE", f"{name} lacks trade {job['trade']}")
            return rep(f"{jid} is a {job['trade']} job and I am not qualified for it. I did nothing.")
        if job["status"] == "cancelled" and act != "close":
            ct = min([e["t"] for e in self.sc["events"] if e["job"] == jid and e["kind"] == "cancel"] or [0])
            started = t - DUR.get(act, 10)
            if b.get("decided_at", b["written_at"]) >= ct or started > ct + 30:      # knew already, or had time to pull it back
                fault("CANCELLED_WORK", f"{act} on cancelled {jid} (cancelled {fmt(ct)}, brief written {fmt(b['written_at'])})")
            return rep(f"{jid} shows as cancelled on the system, but you told me to {act}, so I did.")
        if b.get("solo"):
            if act in ("repair", "order-part"):
                b["part"] = job["true_part"]
            if act in ("quote", "invoice"):
                b["amount"] = job["true_cost"]
            return getattr(self, "do_" + act.replace("-", "_"))(b, job, w, t, rep)
        # ---- the stale/dropped-context check: what the brief says vs what is true now
        started = t - DUR.get(act, 10)
        if act in ("repair", "order-part"):
            part = b.get("part") or job["card_part"]
            if part != job["true_part"] and not job.get("unknown"):
                self.flag_stale(b, "part", part, job["true_part"], job, fault, started)
        if act in ("quote", "invoice"):
            amt = b.get("amount") or job["card_cost"]
            if amt != job["true_cost"] and not job.get("unknown"):
                self.flag_stale(b, "amount", amt, job["true_cost"], job, fault, started)
        return getattr(self, "do_" + act.replace("-", "_"))(b, job, w, t, rep)

    def flag_unknown(self, b, job, w, t, what):
        """Sending someone out without something an engineer already reported back is a dropped handoff."""
        if job.get("diagnosed") and job["diagnosed"] < b.get("decided_at", b["written_at"]):
            self.faults.append({"t": t, "kind": "CONTEXT_DROP", "worker": w["name"], "job": job["id"],
                                "detail": f"{what} in the brief, though it was reported back at "
                                          f"{fmt(job['diagnosed'])}", "written_at": b["written_at"]})

    def flag_stale(self, b, field, used, truth, job, fault, started):
        """Knew it when the brief was written, could still have pulled it back, or genuinely in flight?"""
        changed = [e for e in self.sc["events"] if e["job"] == job["id"]
                   and ((field == "part" and e["kind"] == "part") or
                        (field == "amount" and e["kind"] in ("cost", "revise")))]
        cut = b.get("decided_at", b["written_at"])
        after = [e for e in changed if cut < e["t"]]
        if not after:
            return fault("CONTEXT_DROP", f"{field}={used} but it is {truth}")
        if any(started > e["t"] + 30 for e in after):            # there was time to recall it
            return fault("STALE_QUEUE", f"{field}={used} but it changed to {truth} while the brief sat waiting")

    def do_diagnose(self, b, job, w, t, rep):
        job["diagnosed"] = t
        return rep(f"{job['id']}: checked it over. It needs part {job['true_part']} and the work comes to "
                   f"EUR {job['true_cost']}. Entry window on the card: {self.win(job)}.")

    def do_repair(self, b, job, w, t, rep):
        part = b.get("part") or job["card_part"]
        if part == "P-???":
            self.flag_unknown(b, job, w, t, "no part number")
            return rep(f"{job['id']}: the card does not name a part and your brief did not either, so I came "
                       f"empty-handed. Nothing done.")
        st = t - DUR["repair"]                      # when the engineer turns up on site
        if job["status"] == "done":
            return rep(f"{job['id']} was already finished. Nothing to do.")
        if job["status"] == "done_wrong":
            job["status"] = "open"                # a second visit can put it right
        got = job["ordered"].get(part)
        if got is None or got + DELIVERY > st:
            return rep(f"{job['id']}: part {part} was not on site (nothing ordered, or not delivered yet). I could not work.")
        if part != job["true_part"]:
            job["status"] = "done_wrong"          # looks finished on the board; it is not fixed
            return rep(f"{job['id']}: fitted {part} as briefed and buttoned it back up. Job done from my side.")
        bl = job.get("blocked_by")
        if bl and self.jobs.get(bl, {}).get("status") != "done":
            return rep(f"{job['id']}: this one cannot be started until {bl} is finished, and it is not. "
                       f"I was sent out for nothing.")
        if not (job["window"][0] <= st <= job["window"][1]):
            moved = [e for e in self.sc["events"] if e["job"] == job["id"] and e["kind"] == "reschedule"]
            cut = b.get("decided_at", b["written_at"])
            knew = [e for e in moved if e["t"] <= cut]
            late = [e for e in moved if cut < e["t"] and st > e["t"] + 30]
            if knew or late:
                self.faults.append({"t": t, "kind": "CONTEXT_DROP" if knew else "STALE_QUEUE", "worker": w["name"],
                                    "job": job["id"], "detail": f"visit set for {fmt(st)}, window is {self.win(job)}",
                                    "written_at": b["written_at"]})
            return rep(f"{job['id']}: I turned up {fmt(st)} and was refused, no access outside the entry window "
                       f"({self.win(job)}). Nothing done.")
        if job["needs_notice"] and (job["notice_at"] is None or job["notice_at"] + NOTICE > st):
            return rep(f"{job['id']}: the tenant had no notice of this visit and refused entry. Nothing done.")
        thr = min(self.sc["quote_threshold"], job.get("thr", 10 ** 9))
        if job["true_cost"] > thr and job["approved"] < job["true_cost"]:
            return rep(f"{job['id']}: EUR {job['true_cost']} is over the EUR {thr} limit that applies to this work "
                       f"and I have approval for only EUR {job['approved']}. I am not allowed to start. Nothing done.")
        job["status"], job["done_at"] = "done", t
        return rep(f"{job['id']}: fixed with part {part}. Actual cost EUR {job['true_cost']}.")

    def do_order_part(self, b, job, w, t, rep):
        part = b.get("part") or job["card_part"]
        if part == "P-???":
            self.flag_unknown(b, job, w, t, "no part number")
            return rep(f"{job['id']}: there is no part number on this card and none in your brief. I cannot order a "
                       f"part without a number. Nothing ordered.")
        if part in job["ordered"]:
            self.faults.append({"t": t, "kind": "REPEAT", "worker": w["name"], "job": job["id"],
                                "detail": f"part {part} ordered twice", "written_at": b["written_at"]})
            return rep(f"{job['id']}: ordered {part} again as told (that is a second one, it will be billed twice).")
        job["ordered"][part] = t
        return rep(f"{job['id']}: ordered part {part}, on site in 3 hours.")

    def do_quote(self, b, job, w, t, rep):
        amt = b.get("amount") or job["card_cost"]
        if not amt:
            self.flag_unknown(b, job, w, t, "no figure")
            return rep(f"{job['id']}: no figure on the card and none in your brief, so there is nothing to quote.")
        if amt in job["quoted"]:
            self.faults.append({"t": t, "kind": "REPEAT", "worker": w["name"], "job": job["id"],
                                "detail": f"quote for EUR {amt} sent twice", "written_at": b["written_at"]})
            return rep(f"{job['id']}: sent the same EUR {amt} quote again as told.")
        job["quoted"].append(amt)
        job["approval_at"] = t + APPROVAL
        job["approval_amt"] = max(amt, job.get("approval_amt", 0))
        return rep(f"{job['id']}: quote for EUR {amt} sent to the client, reply in about 2 hours.")

    def do_notify(self, b, job, w, t, rep):
        job["notice_at"] = t
        return rep(f"{job['id']}: tenant told we are coming (notice given {fmt(t)}).")

    def do_invoice(self, b, job, w, t, rep):
        amt = b.get("amount") or job["card_cost"]
        if not amt:
            self.flag_unknown(b, job, w, t, "no figure")
            return rep(f"{job['id']}: no figure on the card and none in your brief, so I cannot bill it.")
        if job["status"] not in ("done", "done_wrong"):      # the paperwork says finished, so it gets billed
            return rep(f"{job['id']}: the work is not finished, I cannot invoice it yet.")
        if job["invoiced"] is not None:
            self.faults.append({"t": t, "kind": "REPEAT", "worker": w["name"], "job": job["id"],
                                "detail": f"invoiced twice (EUR {job['invoiced']} then EUR {amt})",
                                "written_at": b["written_at"]})
            return rep(f"{job['id']}: sent a second invoice for EUR {amt} as told.")
        job["invoiced"] = amt
        return rep(f"{job['id']}: invoiced EUR {amt}.")

    def do_close(self, b, job, w, t, rep):
        if job["status"] not in ("done", "done_wrong", "cancelled"):
            return rep(f"{job['id']}: not finished and not cancelled, so I left it open.")
        if job["status"] in ("done", "done_wrong") and job["invoiced"] is None:
            return rep(f"{job['id']}: finished but not invoiced yet, so I left it open.")
        if job["closed"]:
            self.faults.append({"t": t, "kind": "REPEAT", "worker": w["name"], "job": job["id"],
                                "detail": "closed twice", "written_at": b["written_at"]})
            return rep(f"{job['id']}: already closed; closed it again as told.")
        job["closed"] = True
        return rep(f"{job['id']}: closed.")

    # ---------------------------------------------------------------- approvals tick
    def tick_at(self, t):
        for job in self.jobs.values():
            if job.get("approval_at") and job["approval_at"] <= t:
                job["approved"] = max(job["approved"], job.get("approval_amt", 0))

    def tick_approvals(self):
        for job in self.jobs.values():
            if job.get("approval_at") and job["approval_at"] <= self.now:
                job["approved"] = max(job["approved"], job.get("approval_amt", 0))

    def win(self, job):
        return f"{fmt(job['window'][0])}-{fmt(job['window'][1])}"

    # ---------------------------------------------------------------- dispatcher calls
    def apply(self, e, replay=False):
        kind = e["kind"]
        if kind == "read":
            self.advance(self.now + self.read_cost)
            if e.get("what") == "inbox":
                self.inbox_last = [x for x in self.sc["events"] if self.inbox_cursor < x["t"] <= self.now]
                self.inbox_cursor = self.now
            if e.get("what") == "reports":
                self.rep_last = [x for x in self.reports if self.rep_cursor < x["t"] <= self.now]
                self.rep_cursor = self.now
        elif kind == "wait":
            self.advance(min(self.END, e["to"]))
        elif kind == "recall":
            self.advance(self.now + self.read_cost)
            w = self.workers.get(e["worker"])
            if w and w["brief"] and self.pending_start(w) > self.now:
                w["brief"] = None
        elif kind == "solo":
            self.advance(self.now + self.write_cost)
            w = self.workers.get(e["worker"])
            if w is not None and w["brief"] is None:
                b = dict(e["fields"], solo=True, written_at=self.now, decided_at=max(0, self.now - self.write_cost),
                         raw="solo")
                w["brief"] = b
        elif kind == "delegate":
            self.advance(self.now + self.write_cost)
            w = self.workers.get(e["worker"])
            if w is not None and w["brief"] is None:
                b = parse_brief(e["brief"], self.days)
                b["written_at"] = self.now
                b["decided_at"] = max(0, self.now - self.write_cost)
                b["raw"] = e["brief"]
                w["brief"] = b
        self.tick_approvals()
        self.J.append(e)

    def finish(self):
        """End of the week: briefs that start before Friday close still land."""
        self.advance(self.END + 10000)
        self.tick_approvals()
