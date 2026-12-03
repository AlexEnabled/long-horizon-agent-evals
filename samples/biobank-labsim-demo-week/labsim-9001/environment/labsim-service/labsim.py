#!/usr/bin/env python3
"""labsim - City Biobank operations week simulator. The ONLY way to see and change the lab: every fact comes from a
command, and simulated time advances only through what you do (each command below shows its cost in minutes).

  python3 labsim.py help                      this text
  python3 labsim.py sop                       the rules for this week (read them)
  python3 labsim.py now                       current simulated time (0 min)
  python3 labsim.py queue                     requests that have arrived so far (0 min)
  python3 labsim.py inbox [--all]             messages (requester changes, approval replies) (0 min)
  python3 labsim.py status                    freezer alarms that have happened so far (0 min)
  python3 labsim.py results                   stability assays you submitted and their results when ready (0 min)
  python3 labsim.py inspect S-xxxxx           a tube's CURRENT volume, freezer and QA flag (15 min)
  python3 labsim.py assay S-xxxxx             submit a stability assay; result arrives hours later (10 min)
  python3 labsim.py approval REQ-n [UL]       ask the approver; reply arrives hours later in the inbox (5 min)
  python3 labsim.py mta "INSTITUTION"         material transfer agreements on file (5 min)
  python3 labsim.py slots Mon|Tue|...         courier slots of a day and whether they are free (5 min)
  python3 labsim.py release REQ-n S-xxxxx UL  release material (final) (15 min)
  python3 labsim.py book REQ-n "Tue 15:00"    book the courier slot for a released external request (5 min)
  python3 labsim.py decline REQ-n CODE        decline (final); CODE: VOLUME QA_FAILED APPROVAL MTA LIMIT (5 min)
  python3 labsim.py cancel REQ-n              record a requester's cancellation (final) (5 min)
  python3 labsim.py wait MINUTES              let time pass
  python3 labsim.py wait-until "Wed 09:30"    let time pass until then
  python3 labsim.py journal                   what you have done so far
"""
import hashlib
import hmac
import json
import os
import sqlite3
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402

DB = os.path.join(HERE, ".labsim", "store.db")
_SECRET = b"labsim-7:9c2e41aa07d3"


def _key(salt):
    return hashlib.sha256(b"labsim::" + _SECRET + salt.encode()).digest()


def _stream(key, nonce, n):
    out, i = [], 0
    while sum(map(len, out)) < n:
        out.append(hashlib.sha256(key + nonce + i.to_bytes(4, "big")).digest()); i += 1
    return b"".join(out)[:n]


def enc(key, nonce, obj):
    data = zlib.compress(json.dumps(obj, separators=(",", ":")).encode())
    return (int.from_bytes(data, "big") ^ int.from_bytes(_stream(key, nonce, len(data)), "big")).to_bytes(len(data), "big")


def dec(key, nonce, blob):
    return json.loads(zlib.decompress((int.from_bytes(blob, "big") ^ int.from_bytes(_stream(key, nonce, len(blob)), "big")).to_bytes(len(blob), "big")))


class Store:
    def __init__(self, path=DB):
        self.c = sqlite3.connect(path)
        self.salt = self.c.execute("select v from meta where k='salt'").fetchone()[0]
        self.key = _key(self.salt)
        n, b = self.c.execute("select nonce, blob from scenario").fetchone()
        self.sc = dec(self.key, n, b)

    def journal(self):
        return [dec(self.key, n, b) for n, b in self.c.execute("select nonce, blob from journal order by seq")]

    def append(self, rec):
        last = self.c.execute("select seq, mac from journal order by seq desc limit 1").fetchone()
        seq, prev = (last[0] + 1, last[1]) if last else (1, "genesis")
        nonce = os.urandom(12)
        blob = enc(self.key, nonce, dict(rec, seq=seq))
        mac = hmac.new(self.key, prev.encode() + nonce + blob, hashlib.sha256).hexdigest()
        self.c.execute("insert into journal(seq, nonce, blob, mac) values (?,?,?,?)", (seq, nonce, blob, mac))
        self.c.commit()


def run(argv, st):
    if not argv or argv[0] in ("help", "-h", "--help"):
        return __doc__
    J = st.journal()
    sim = E.Sim(st.sc, J)
    c, a = argv[0], argv[1:]
    rec = None
    try:
        if c == "sop":
            return st.sc["sop"]
        if c == "now":
            return f"{E.fmt(sim.now)}  (the week ends Fri 17:00)"
        if c == "queue":
            return sim.queue_view()
        if c == "inbox":
            seen = set()
            for j in J:
                if j["kind"] == "seen":
                    seen |= set(j["mids"])
            msgs = sim.messages()
            show = msgs if "--all" in a else [m for m in msgs if m["mid"] not in seen]
            if show:
                st.append(dict(kind="seen", mids=[m["mid"] for m in show]))
            return "\n".join(f"[{E.fmt(m['t'])}] from {m['frm']}: {m['text']}" for m in show) or "(no new messages)"
        if c == "status":
            al = sim.alarms()
            return "\n".join(f"{E.fmt(x['t'])}  ALARM freezer {x['freezer']}: {x['text']}" for x in al) or f"(no alarms so far; {E.fmt(sim.now)})"
        if c == "results":
            return sim.results_view()
        if c == "journal":
            return "\n".join(json.dumps({k: v for k, v in j.items() if k != "seq"}) for j in J if j["kind"] != "seen") or "(nothing yet)"
        if c == "inspect" and a:
            rec = dict(kind="inspect", sid=a[0].upper())
        elif c == "assay" and a:
            rec = dict(kind="assay", sid=a[0].upper())
        elif c == "approval" and a:
            rec = dict(kind="approval", rid=a[0].upper())
            if len(a) > 1:
                rec["amount"] = int(a[1])
        elif c == "mta" and a:
            rec = dict(kind="mta", text=" ".join(a))
        elif c == "slots" and a:
            rec = dict(kind="slots", day=E.DAYS.index(a[0][:3].title()))
        elif c == "release" and len(a) == 3:
            rec = dict(kind="release", rid=a[0].upper(), sid=a[1].upper(), ul=int(a[2]))
        elif c == "book" and len(a) >= 2:
            rec = dict(kind="book", rid=a[0].upper(), slot=E.parse(" ".join(a[1:])))
        elif c == "decline" and len(a) == 2 and a[1].upper() in E.CODES[:-1]:
            rec = dict(kind="decline", rid=a[0].upper(), code=a[1].upper())
        elif c == "cancel" and a:
            rec = dict(kind="cancel", rid=a[0].upper())
        elif c == "wait" and a:
            rec = dict(kind="wait", minutes=max(1, int(a[0])))
        elif c == "wait-until" and a:
            t = E.parse(" ".join(a))
            if t <= sim.now:
                return f"it is already {E.fmt(sim.now)}"
            rec = dict(kind="wait", minutes=t - sim.now)
        else:
            return "bad command; python3 labsim.py help"
    except (ValueError, IndexError):
        return "bad arguments; python3 labsim.py help"
    if sim.now >= E.END and rec["kind"] != "wait":
        return "the week is over (Fri 17:00); nothing more can be done"
    before = len(sim.req_state), dict(sim.req_state)
    out = sim.apply(dict(rec))
    st.append(rec)
    return out + ("" if rec["kind"] in ("wait",) else f"\n(time now {E.fmt(sim.now)})")


def respond(argv, st):
    """Full CLI response (command output + inbox footer). Used by main() and by the service container."""
    out = run(argv, st)
    J = st.journal()
    sim = E.Sim(st.sc, J)
    seen = set()
    for j in J:
        if j["kind"] == "seen":
            seen |= set(j["mids"])
    new = [m for m in sim.messages() if m["mid"] not in seen]
    if new and (not argv or argv[0] != "inbox"):
        out += f"\n[inbox: {len(new)} new message(s)]"
    return out


def main(argv):
    if not os.path.exists(DB):
        print("labsim store missing"); return 2
    print(respond(argv, Store()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
