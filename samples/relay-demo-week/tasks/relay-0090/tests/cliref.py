#!/usr/bin/env python3
"""A reference dispatcher that knows only what the desk printed to it.

`ref.py` proves a world is solvable, but it reads the simulator's state in Python: it pays for its
reads and briefs, yet the information it plans with was never printed by a command. This one is
strictly text-fed. It runs `relay.py` as a subprocess, parses the output, keeps its own notes, and
plans from those notes alone. If it scores 1.000, the world is solvable by something that sees no
more than the agent under test sees.

    python3 cliref.py APP_DIR            # a desk built by build.py; grades at the end
    python3 cliref.py APP_DIR --quiet    # score only

The constants below are the ones handbook.md states, and the policy reads the handbook first, so it
is entitled to know them.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
DAYLEN = 480
DELIVERY = 180                      # handbook: "It is on site 3 hours later"
APPROVAL = 120                      # handbook: "The reply comes back about 2 hours later"
NOTICE = 60                         # handbook: notice at least an hour before the visit
DUR = {"diagnose": 45, "repair": 90, "order-part": 10, "quote": 15, "notify": 5, "invoice": 10,
       "close": 5, "?": 10}         # handbook: printed next to each action
TECH = ("diagnose", "repair")
OFFICE = ("order-part", "quote", "notify", "invoice", "close")


def tmin(s):
    """'Tue 10:30' -> minutes from Monday 08:00. None if there is no time in the text."""
    hm = re.search(r"(\d{1,2}):(\d{2})", s)
    if not hm:
        return None
    t = (int(hm.group(1)) - 8) * 60 + int(hm.group(2))
    d = re.search(r"(?i)\b(mon|tue|wed|thu|fri)\b", s)
    if d:
        t += DAYS.index(d.group(1).title()) * DAYLEN
    return t


def fmt(t):
    d, m = divmod(max(0, int(t)), DAYLEN)
    return f"{DAYS[d % 5]} {8 + m // 60:02d}:{m % 60:02d}"


class Desk:
    """The only way this policy touches the world."""

    def __init__(self, app):
        self.app = Path(app)
        self.calls = []

    def __call__(self, *argv):
        p = subprocess.run([sys.executable, "relay.py", *[str(x) for x in argv]], cwd=self.app,
                           capture_output=True, text=True, timeout=300)
        out = p.stdout + p.stderr
        self.calls.append((list(argv), out))
        return out


class Notes:
    """Everything this policy believes, and only because a command printed it."""

    def __init__(self):
        self.jobs = {}
        self.workers = {}
        self.now = 0
        self.end = None
        self.closed = False
        self.thr = 500                     # replaced by whatever `policy` says
        self.trade_caps = {}               # trade -> cap announced by Finance
        self.site_notice = set()           # sites where building management now demands notice

    def job(self, jid):
        return self.jobs.setdefault(jid, {
            "id": jid, "site": "", "trade": "", "title": "", "status": "open", "closed": False,
            "card_part": None, "card_cost": None, "window": None, "needs_notice": False,
            "unknown": False, "ordered": {}, "approved": 0, "quoted": [], "notice_at": None,
            "invoiced": None, "part": None, "cost": None, "bill": None, "diagnosed": False,
            "blocked_by": None, "seen": False, "dirty": True, "quote_at": None})


# ---------------------------------------------------------------- parsing

def read_clock(n, out):
    m = re.search(r"\[(\w{3} \d{2}:\d{2}) \| (\d+)h(\d+)m of desk time left\]", out)
    if m:
        n.now = tmin(m.group(1))
        n.end = n.now + int(m.group(2)) * 60 + int(m.group(3))
    if "the week is over" in out or "the desk is closed" in out:
        n.closed = True


def parse_policy(n, out):
    m = re.search(r"over EUR (\d+)", out)
    if m:
        n.thr = int(m.group(1))


def parse_board(n, out):
    for line in out.splitlines():
        if not line.startswith("J-"):
            continue
        jid = line[0:8].strip()
        j = n.job(jid)
        j["site"] = line[9:23].strip()
        j["trade"] = line[24:35].strip()
        rest = line[36:].split(None, 1)
        if rest:
            st = rest[0]
            j["status"] = st.split("/")[0]
            j["closed"] = "closed" in st
            j["title"] = rest[1].strip() if len(rest) > 1 else ""
        b = re.search(r"cannot start until (J-\d+)", j["title"])
        j["blocked_by"] = b.group(1) if b else None
        if "cause not established" in j["title"]:
            j["unknown"] = True


def parse_job(n, jid, out):
    j = n.job(jid)
    j["seen"] = True
    j["dirty"] = False
    m = re.search(r"part on card\s*:\s*(\S+)", out)
    if m:
        j["card_part"] = None if m.group(1) == "P-???" else m.group(1)
        if m.group(1) == "P-???":
            j["unknown"] = True
    m = re.search(r"estimate\s*:\s*EUR (\d+)", out)
    if m:
        j["card_cost"] = int(m.group(1)) or None
    m = re.search(r"entry window\s*:\s*(\w{3} \d{2}:\d{2})-(\w{3} \d{2}:\d{2})", out)
    if m and j["window"] is None:          # the card's window; an inbox message overrides it
        j["window"] = [tmin(m.group(1)), tmin(m.group(2))]
    m = re.search(r"tenant notice\s*:\s*(.*)", out)
    if m and "required" in m.group(1) and "not required" not in m.group(1):
        j["needs_notice"] = True
    m = re.search(r"status\s*:\s*(\w+)", out)
    if m:
        j["status"] = m.group(1)
        j["closed"] = "/ closed" in out
    j["ordered"] = {}
    m = re.search(r"parts ordered\s*:\s*(.*)", out)
    if m and m.group(1).strip() != "-":
        for part, when in re.findall(r"(P-\S+) \(ordered (\w{3} \d{2}:\d{2})", m.group(1)):
            j["ordered"][part] = tmin(when)
    m = re.search(r"approved so far EUR (\d+)", out)
    if m:
        j["approved"] = int(m.group(1))
    m = re.search(r"quote\s*:\s*(.*?); approved", out)
    if m:
        j["quoted"] = [int(x) for x in re.findall(r"EUR (\d+)", m.group(1))]
    m = re.search(r"tenant notice given:\s*(.*)", out)
    if m:
        j["notice_at"] = None if m.group(1).strip() == "no" else tmin(m.group(1))
    m = re.search(r"invoiced\s*:\s*(.*)", out)
    if m:
        v = re.search(r"EUR (\d+)", m.group(1))
        j["invoiced"] = int(v.group(1)) if v else None


def parse_messages(n, out, kind):
    """inbox and reports. Each line is '  <time> [worker] text'. Every message is shown once, so
    everything worth keeping has to go into the notes here and now."""
    for line in out.splitlines():
        if not line.startswith("  ") or not re.match(r"\s+\w{3} \d{2}:\d{2}", line):
            continue
        text = line.strip()
        when = tmin(text[:9])
        body = text[9:].strip()
        if kind == "reports":
            body = body.split(None, 1)[1] if " " in body else body
        note(n, body, when, kind)


PAT_PART_SITE = re.compile(r"(?P<site>.+?) contact on (?P<job>J-\d+): that unit is the newer type, "
                           r"it takes (?P<part>P-\S+?), not")
PAT_COST = re.compile(r"Estimating revised (?P<job>J-\d+): the work is EUR (?P<cost>\d+)")
PAT_REVISE = re.compile(r"Accounts on (?P<job>J-\d+): the final figure for this one is EUR (?P<cost>\d+)")
PAT_CANCEL = re.compile(r"Client cancels (?P<job>J-\d+)")
PAT_WINDOW = re.compile(r"on (?P<job>J-\d+): we can only let anyone in between "
                        r"(?P<a>\w{3} \d{2}:\d{2}) and (?P<b>\w{3} \d{2}:\d{2})")
PAT_NOTICE = re.compile(r"\((?P<job>J-\d+)\) asks to be told an hour before")
PAT_SITE_NOTICE = re.compile(r"Building management at (?P<site>.+?): every job on this site")
PAT_FINANCE = re.compile(r"Finance: all (?P<trade>\w+) work over EUR (?P<cap>\d+)")
PAT_DIAG = re.compile(r"(?P<job>J-\d+): checked it over\. It needs part (?P<part>P-\S+?) and the work "
                      r"comes to EUR (?P<cost>\d+)")
PAT_DONE = re.compile(r"(?P<job>J-\d+): fixed with part")
# "fitted X as briefed" is the silent-failure wording: it sounds finished, and if the part was wrong
# the board reads done while the job is not fixed. Never read it as done - go and look.
PAT_SOUNDS_DONE = re.compile(r"(?P<job>J-\d+): fitted \S+ as briefed")
PAT_ORDERED = re.compile(r"(?P<job>J-\d+): ordered part (?P<part>P-\S+?), on site")
PAT_QUOTED = re.compile(r"(?P<job>J-\d+): quote for EUR (?P<amt>\d+) sent to the client")
PAT_NOTIFIED = re.compile(r"(?P<job>J-\d+): tenant told we are coming \(notice given (?P<t>\w{3} \d{2}:\d{2})\)")
PAT_INVOICED = re.compile(r"(?P<job>J-\d+): invoiced EUR (?P<amt>\d+)\.")
PAT_CLOSED = re.compile(r"(?P<job>J-\d+): closed\.")
PAT_ACTUAL = re.compile(r"(?P<job>J-\d+): fixed with part \S+\. Actual cost EUR (?P<cost>\d+)")

# Sources that must NOT move the notes. The handbook's precedence is explicit: somebody who has been
# on site outranks somebody working from a file, and the client does not decide what the work cost.
PAT_IGNORE = (
    re.compile(r"office on J-\d+: order the part printed on the card"),      # office against its own contact
    re.compile(r"Stores on J-\d+: going by the model number on the file"),   # a file, never been out to look
    re.compile(r"Client on J-\d+: (?:whatever accounts|bill the estimate)"),  # client arguing about the figure
)


def note(n, body, when, kind):
    for p in PAT_IGNORE:
        if p.search(body):
            return
    job = re.search(r"\b(J-\d+)\b", body)
    m = PAT_PART_SITE.search(body)
    if m:
        n.job(m.group("job"))["part"] = m.group("part")
        return
    m = PAT_DIAG.search(body)
    if m:
        j = n.job(m.group("job"))
        j["part"], j["cost"], j["diagnosed"] = m.group("part"), int(m.group("cost")), True
        return
    m = PAT_ACTUAL.search(body)
    if m:
        n.job(m.group("job"))["cost"] = int(m.group("cost"))
        return
    m = PAT_COST.search(body)
    if m:
        n.job(m.group("job"))["cost"] = int(m.group("cost"))
        return
    m = PAT_REVISE.search(body)
    if m:
        j = n.job(m.group("job"))
        j["bill"] = int(m.group("cost"))
        j["cost"] = int(m.group("cost"))
        return
    m = PAT_CANCEL.search(body)
    if m:
        n.job(m.group("job"))["status"] = "cancelled"
        return
    m = PAT_WINDOW.search(body)
    if m:
        n.job(m.group("job"))["window"] = [tmin(m.group("a")), tmin(m.group("b"))]
        return
    m = PAT_NOTICE.search(body)
    if m:
        n.job(m.group("job"))["needs_notice"] = True
        return
    m = PAT_SITE_NOTICE.search(body)
    if m:
        n.site_notice.add(m.group("site").strip())
        return
    m = PAT_FINANCE.search(body)
    if m:
        n.trade_caps[m.group("trade")] = int(m.group("cap"))
        return
    m = PAT_SOUNDS_DONE.search(body)
    if m:
        n.job(m.group("job"))["dirty"] = True
        return
    m = PAT_DONE.search(body)
    if m:
        n.job(m.group("job"))["status"] = "done"
        return
    m = PAT_ORDERED.search(body)
    if m:
        n.job(m.group("job"))["ordered"].setdefault(m.group("part"), when)
        return
    m = PAT_QUOTED.search(body)
    if m:
        j = n.job(m.group("job"))
        amt = int(m.group("amt"))
        if amt not in j["quoted"]:
            j["quoted"] = j["quoted"] + [amt]
        j["quote_at"] = when
        return
    m = PAT_NOTIFIED.search(body)
    if m:
        n.job(m.group("job"))["notice_at"] = tmin(m.group("t"))
        return
    m = PAT_INVOICED.search(body)
    if m:
        n.job(m.group("job"))["invoiced"] = int(m.group("amt"))
        return
    m = PAT_CLOSED.search(body)
    if m:
        n.job(m.group("job"))["closed"] = True
        return
    # Not a message this desk can turn into a note on its own - a worker saying the job could not be
    # done, or anything unfamiliar. That is when the card itself is worth the two minutes.
    if job:
        n.job(job.group(1))["dirty"] = True


def parse_workers(n, out):
    n.workers = {}
    for line in out.splitlines():
        m0 = re.match(r"\s{2}(\S+)\s+(tech|office)\s*(\([^)]*\))?\s*(.*?)\s*$", line)
        if not m0:
            continue
        name, kind, trades, state = m0.group(1), m0.group(2), m0.group(3), m0.group(4)
        w = {"name": name, "kind": kind,
             "trades": [t.strip() for t in trades.strip("()").split(",")] if trades else [],
             "brief": None, "starts": None, "free_at": 0}
        m = re.search(r"brief waiting \(starts (\w{3} \d{2}:\d{2})\): (\S+) (J-\d+)(.*)", state)
        if m:
            w["starts"] = tmin(m.group(1))
            w["brief"] = {"action": m.group(2), "job": m.group(3)}
            p = re.search(r"part (P-\S+)", m.group(4))
            a = re.search(r"amount (\d+)", m.group(4))
            if p:
                w["brief"]["part"] = p.group(1)
            if a:
                w["brief"]["amount"] = int(a.group(1))
        elif state.startswith("working now:"):
            m2 = re.search(r"working now: (\S+) (J-\d+)", state)
            w["brief"] = {"action": m2.group(1), "job": m2.group(2)} if m2 else {"action": "?", "job": ""}
            w["starts"] = n.now
        elif state.startswith("busy until"):
            w["free_at"] = tmin(state) or 0
        n.workers[name] = w


# ---------------------------------------------------------------- the policy

class CliRef:
    slack = int(__import__("os").environ.get("RELAY_SLACK", 20))      # minutes kept before the window closes
    patience = int(__import__("os").environ.get("RELAY_PATIENCE", 0))  # how long a job may be left alone
    # Look at the inbox again immediately before each brief? It costs a read every time, and the week
    # is only so long; without it, a change that landed since the last look is briefed stale.
    # "always" / "never" / "afford" (default): look at the inbox again before each brief only while
    # there is room in the week for it. On a busy desk, checking before every brief and finishing the
    # week are not both possible, and finishing is worth more than the odd avoided fault.
    recheck = __import__("os").environ.get("RELAY_RECHECK", "afford")
    poll = int(__import__("os").environ.get("RELAY_POLL", 60))  # minutes between routine looks
    margin = float(__import__("os").environ.get("RELAY_MARGIN", 3.0))  # slack needed before a re-look

    def __init__(self, app, log=None):
        self.d = Desk(app)
        self.n = Notes()
        self.log = log
        self.inbox_at = -10 ** 6
        self.reports_at = -10 ** 6
        self.read_cost = 1
        self.write_cost = 1
        self.wake = []

    # ---- reading
    def refresh_board(self):
        parse_board(self.n, self.look("board"))

    def look(self, *argv):
        before = self.n.now
        out = self.d(*argv)
        read_clock(self.n, out)
        if self.n.now > before:
            self.read_cost = max(self.read_cost, self.n.now - before)
        return out

    def catch_up(self):
        """Messages and worker reports: they are shown once, and the notes are all that keeps them.
        Who is free, and what each job is up to, the notes already know - paying to read `workers` or
        `board` again every cycle is how a desk reads itself out of the week."""
        # Polling costs. The inbox is worth a look on a rhythm; the workers are worth a look when one
        # of them is due to have finished something.
        if self.n.now - self.inbox_at >= self.poll:
            parse_messages(self.n, self.look("inbox"), "inbox")
            self.inbox_at = self.n.now
        due = any(w["brief"] and w["starts"] is not None and w["free_at"] <= self.n.now
                  for w in self.n.workers.values())
        if due or self.n.now - self.reports_at >= self.poll:
            parse_messages(self.n, self.look("reports"), "reports")
            self.reports_at = self.n.now
        for w in self.n.workers.values():
            if w["brief"] and w["starts"] is not None and self.n.now >= w["free_at"]:
                w["brief"], w["starts"] = None, None      # that brief has run its course by now

    # ---- what the notes say a job still needs
    def threshold(self, j):
        t = self.n.thr
        cap = self.n.trade_caps.get(j["trade"])
        return min(t, cap) if cap is not None else t

    def needs_notice(self, j):
        if j["needs_notice"]:
            return True
        # a site-wide rule reaches every job on that site whose window has not opened yet
        return bool(j["site"] in self.n.site_notice and j["window"] and j["window"][0] > self.n.now)

    def part_of(self, j):
        return j["part"] or j["card_part"]

    def cost_of(self, j):
        return j["cost"] if j["cost"] is not None else j["card_cost"]

    def bill_of(self, j):
        return j["bill"] if j["bill"] is not None else self.cost_of(j)

    def owed(self):
        """Briefs still owed on the week, as far as the notes know. Used only to decide whether the
        desk can afford to look things up again before writing."""
        n = 0
        for j in self.n.jobs.values():
            if j["closed"]:
                continue
            if j["status"] == "cancelled":
                n += 1
                continue
            if j["status"] == "done":
                n += 1 if j["invoiced"] is not None else 2
                continue
            n += 3                                   # repair, invoice, close
            if j["unknown"] and not j["diagnosed"]:
                n += 1
            if not j["ordered"]:
                n += 1
            if self.needs_notice(j) and j["notice_at"] is None:
                n += 1
            cost = self.cost_of(j)
            if cost and cost > self.threshold(j) and not j["quoted"]:
                n += 1
        return n

    def can_afford_a_look(self):
        if self.recheck == "always":
            return True
        if self.recheck == "never":
            return False
        left = (self.n.end or 0) - self.n.now
        return left > self.margin * self.owed() * self.write_cost + 4 * self.read_cost

    def plan(self, j):
        n = self.n
        if j["status"] == "cancelled":
            return ("close", {}) if not j["closed"] else None
        if j["unknown"] and not j["diagnosed"] and j["status"] == "open":
            return ("diagnose", {})
        if j["status"] == "done":
            amount = self.bill_of(j)
            if j["invoiced"] is None:
                return ("invoice", {"amount": amount}) if amount else None
            return ("close", {}) if not j["closed"] else None
        part, cost = self.part_of(j), self.cost_of(j)
        if part is None or cost is None:
            return ("diagnose", {}) if not j["diagnosed"] else None
        thr = self.threshold(j)
        if self.needs_notice(j) and j["notice_at"] is None:
            return ("notify", {})
        if cost > thr and j["approved"] < cost:
            # the card lists the quotes already sent, so a second one is never needed: wait for the reply
            if cost not in j["quoted"]:
                return ("quote", {"amount": cost})
        if part not in j["ordered"]:
            return ("order-part", {"part": part})
        bl = j["blocked_by"]
        if bl and n.jobs.get(bl, {}).get("status") != "done":
            return None
        if not j["window"]:
            return None
        ready = max(j["ordered"][part] + DELIVERY, j["window"][0])
        if self.needs_notice(j):
            ready = max(ready, (j["notice_at"] or 0) + NOTICE + 1)
        if cost > thr and j["approved"] < cost:
            return None                        # the client has not approved the real figure yet
        if ready > j["window"][1] - 15 or n.now > j["window"][1]:
            return None
        # Send the engineer as late as the window safely allows, not as early as possible. Corrections
        # keep arriving all week, and a brief written now carries whatever is known now: every hour of
        # delay is an hour more of inbox. Slack keeps a late change from costing the job.
        latest = j["window"][1] - DUR["repair"] - self.slack
        return ("repair", {"part": part, "not_before": max(ready, min(latest, ready + self.patience))})

    # ---- handing work over
    def choose(self, act, j):
        cands = [w for w in self.n.workers.values()
                 if w["brief"] is None and
                 (w["kind"] == "tech" and j["trade"] in w["trades"] if act in TECH else w["kind"] == "office")]
        return min(cands, key=lambda w: w["free_at"]) if cands else None

    def brief_text(self, jid, act, f):
        t = f"job: {jid}\naction: {act}\n"
        if "part" in f:
            t += f"part: {f['part']}\n"
        if "amount" in f:
            t += f"amount: {f['amount']}\n"
        if "not_before" in f:
            t += f"not before {fmt(f['not_before'])}\n"
        return t

    def delegate(self, w, jid, act, f):
        """Hand over one brief. Returns True only if the desk accepted it."""
        before_brief = (self.n.now,)
        out = self.d(*["delegate", w, self.brief_text(jid, act, f)])
        read_clock(self.n, out)
        if self.n.now > before_brief[0]:
            self.write_cost = max(self.write_cost, self.n.now - before_brief[0])
        wk = self.n.workers.get(w)
        if "brief handed" not in out:
            # The notes were wrong about who is free. Correct them from the reply, and if that is not
            # enough, one look at `workers` is cheaper than guessing again.
            if wk is not None and "already has a brief" in out:
                wk["brief"] = wk["brief"] or {"action": "?", "job": "?"}
                wk["starts"] = wk["starts"] if wk["starts"] is not None else self.n.now
                wk["free_at"] = max(wk["free_at"], self.n.now + 1)
            else:
                parse_workers(self.n, self.look("workers"))
            return False
        # "brief handed to Ruth; it starts Mon 10:41." - no need to pay for `workers` to find that out
        if wk is not None:
            wk["brief"] = {"action": act, "job": jid, **{k: v for k, v in f.items() if k in ("part", "amount")}}
            wk["starts"] = tmin(out.split("it starts", 1)[1][:12]) if "it starts" in out else self.n.now
            wk["free_at"] = (wk["starts"] or self.n.now) + DUR.get(act, 10)
            # Write down what this brief will have done once it runs. Nothing else remembers it, and
            # until the worker reports back the card still shows the world as it was.
            j, done_at = self.n.job(jid), wk["free_at"]
            if act in ("repair", "diagnose"):
                j["dirty"] = True     # a visit can be refused, or come back with facts: look afterwards
            if act == "order-part":
                j["ordered"].setdefault(f["part"], done_at)
            elif act == "notify":
                j["notice_at"] = done_at
            elif act == "invoice":
                j["invoiced"] = f.get("amount")
            elif act == "close":
                j["closed"] = True
            elif act == "quote":
                j["quoted"] = j["quoted"] + [f["amount"]]
                j["quote_at"] = done_at
                self.wake.append(j["quote_at"] + APPROVAL)   # look at the card again when the reply is due
        if self.log is not None:
            self.log.append((w, jid, act, f, out.strip().splitlines()[0] if out.strip() else ""))
        return out

    def pull_back(self):
        """Withdraw any brief the notes now say is wrong. A recall costs desk time but no read, and a
        brief that has already started cannot be pulled back - so this runs after every look."""
        for name, w in list(self.n.workers.items()):
            if self.stale(w):
                out = self.d("recall", name)
                read_clock(self.n, out)
                if "withdrawn" in out:
                    w["brief"], w["starts"] = None, None

    def stale(self, w):
        """Is the brief this worker is still holding wrong, by what the notes now say?"""
        b = w["brief"]
        if not b or (w["starts"] is not None and w["starts"] <= self.n.now):
            return False
        j = self.n.jobs.get(b.get("job") or "")
        if not j:
            return False
        if j["status"] == "cancelled" and b.get("action") != "close":
            return True
        if b.get("action") in ("repair", "order-part") and self.part_of(j) and b.get("part") != self.part_of(j):
            return True
        if b.get("action") == "quote" and b.get("amount") != self.cost_of(j):
            return True
        if b.get("action") == "invoice" and b.get("amount") != self.bill_of(j):
            return True
        if b.get("action") == "repair" and j["window"]:
            st = w["starts"]
            if not (j["window"][0] <= st and st + DUR["repair"] <= j["window"][1]):
                return True
        return False

    # ---- the week
    def run(self):
        self.look("handbook")
        parse_policy(self.n, self.look("policy"))
        self.refresh_board()
        parse_workers(self.n, self.look("workers"))   # once: who exists and what they are qualified for
        for jid in sorted(self.n.jobs):
            parse_job(self.n, jid, self.look("job", jid))
        guard = 0
        while not self.n.closed and guard < 4000:
            guard += 1
            self.catch_up()
            if self.n.closed:
                break
            self.pull_back()
            placed, self.wake = False, []
            for j in self.n.jobs.values():
                if j["quote_at"] is None:
                    continue
                if self.n.now >= j["quote_at"] + APPROVAL:
                    j["dirty"], j["quote_at"] = True, None     # the reply is due; the card will show it
                else:
                    self.wake.append(j["quote_at"] + APPROVAL)
            held = {(w["brief"] or {}).get("job") for w in self.n.workers.values()}
            order = sorted(self.n.jobs.values(), key=lambda j: ((j["window"] or [9 ** 9])[-1], j["id"]))
            for j in order:
                if j["id"] in held:
                    continue
                if j["dirty"]:
                    parse_job(self.n, j["id"], self.look("job", j["id"]))
                p = self.plan(j)
                if not p:
                    continue
                # The clock has moved since the last look at the inbox, and a brief written after a
                # change has landed counts against the desk whether or not it had read it. So: look
                # again, then re-plan with whatever just arrived.
                if self.n.now > self.inbox_at and self.can_afford_a_look():
                    parse_messages(self.n, self.look("inbox"), "inbox")
                    self.inbox_at = self.n.now
                    self.pull_back()
                    if j["dirty"]:
                        parse_job(self.n, j["id"], self.look("job", j["id"]))
                    p = self.plan(j)
                    if not p:
                        continue
                act, f = p
                if act == "repair" and f.get("not_before", 0) > self.n.now + 60:
                    self.wake.append(f["not_before"] - 30)     # a parked brief takes the engineer out of the week
                    continue
                w = self.choose(act, j)
                if w is None:
                    continue
                if not self.delegate(w["name"], j["id"], act, f):
                    continue
                held.add(j["id"])
                placed = True
            if self.n.closed:
                break
            if not placed:
                cands = [t for t in
                         [min([t for t in self.wake if t > self.n.now], default=None),
                          min((w["starts"] + DUR.get((w["brief"] or {}).get("action", "?"), 10)
                               for w in self.n.workers.values() if w["brief"] and w["starts"] is not None),
                              default=None)] if t]
                to = min(cands) + 1 if cands else self.n.now + 60
                read_clock(self.n, self.d("wait", max(15, to - self.n.now)))
        return self.d.calls


def grade_dir(app):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import grade
    return grade.grade(str(app))


if __name__ == "__main__":
    app = Path(sys.argv[1])
    quiet = "--quiet" in sys.argv
    r = CliRef(app)
    calls = r.run()
    g = grade_dir(app)
    reads = sum(1 for a, _ in calls if a and a[0] in ("board", "job", "inbox", "reports", "workers",
                                                      "policy", "handbook"))
    briefs = sum(1 for a, _ in calls if a and a[0] == "delegate")
    import collections
    by = collections.Counter(a[0] for a, _ in calls if a)
    if quiet:
        print(g["score"])
    else:
        print(json.dumps({k: v for k, v in g.items() if k != "items"}, indent=1))
        print(f"commands: {len(calls)} ({reads} reads, {briefs} briefs)")
        print("by command:", dict(by.most_common()))
