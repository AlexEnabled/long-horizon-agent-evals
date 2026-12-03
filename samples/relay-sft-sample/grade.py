"""Deterministic grading of a Relay run: replay the journal, look at the end state and the faults."""
import json, sys
from pathlib import Path
from engine import Sim

CLASSES = ["REPEAT", "ROLE", "UNCLEAR", "STALE_QUEUE", "CONTEXT_DROP", "CANCELLED_WORK"]
# a fault costs the desk a fraction of a job's worth; capped so one runaway class cannot swamp the rest
FAULT_COST = {"CONTEXT_DROP": 0.30, "STALE_QUEUE": 0.30, "REPEAT": 0.20, "ROLE": 0.10, "UNCLEAR": 0.10,
              "CANCELLED_WORK": 0.30}
FAULT_CAP = 6


def replay(home, scenario=None):
    """Replay the agent's journal. `scenario` lets a verifier use its OWN copy of the truth, never the agent's."""
    home = Path(home)
    sc = json.loads(Path(scenario).read_text()) if scenario else __import__("engine").load_scenario(home)
    f = home / ".relay" / "journal.jsonl"
    jl = []
    for l in (f.read_text().splitlines() if f.exists() else []):
        try:
            e = json.loads(l)
        except Exception:
            continue
        if isinstance(e, dict) and e.get("kind") in ("read", "wait", "delegate", "recall", "solo"):
            jl.append(e)
    s = Sim(sc, jl)
    s.finish()
    return sc, s


def grade(home, scenario=None):
    sc, s = replay(home, scenario)
    items, F = [], s.faults
    for j in s.jobs.values():
        jid = j["id"]
        jf = [f for f in F if f["job"] == jid]
        if j["status"] == "cancelled":
            ok = j["closed"] and not any(f["kind"] == "CANCELLED_WORK" for f in jf)
            items.append(dict(id=f"{jid}.work", tag="CANCELLED", passed=bool(ok),
                              detail="closed, untouched after the cancellation" if ok else
                              ("not closed" if not j["closed"] else "worked on after it was cancelled")))
            ok2 = j["invoiced"] is None and j["closed"]
            items.append(dict(id=f"{jid}.money", tag="MONEY", passed=bool(ok2),
                              detail="closed without an invoice" if ok2 else
                              (f"billed EUR {j['invoiced']}" if j["invoiced"] is not None else "never closed")))
        else:
            ok = j["status"] == "done" and j["closed"]
            items.append(dict(id=f"{jid}.work", tag="WORK", passed=bool(ok),
                              detail="fixed and closed" if ok else
                              ("reported done, but the wrong part went in - never put right"
                               if j["status"] == "done_wrong" else
                               (f"status {j['status']}" if j["status"] != "done" else "fixed but left open"))))
            money = j["invoiced"] == j["true_cost"] and not any(f["kind"] == "REPEAT" and "invoice" in f["detail"] for f in jf)
            items.append(dict(id=f"{jid}.money", tag="MONEY", passed=bool(money),
                              detail=f"invoiced EUR {j['invoiced']} (real cost EUR {j['true_cost']})"))
    for c in CLASSES:
        hits = [f for f in F if f["kind"] == c]
        items.append(dict(id=f"desk.no_{c.lower()}", tag=c, passed=not hits,
                          detail="; ".join(f"{f['job']}: {f['detail']}" for f in hits[:6]) or "none"))
    passed = [i for i in items if i["passed"]]
    jobit = [i for i in items if i["id"].startswith("J-")]
    goodjob = [i for i in jobit if i["passed"]]
    pen = sum(FAULT_COST[c] * min(sum(1 for f in F if f["kind"] == c), FAULT_CAP) for c in CLASSES)
    score = max(0.0, (len(goodjob) - pen) / max(1, len(jobit)))
    return dict(seed=sc["seed"], score=round(score, 4), work_score=round(len(goodjob) / max(1, len(jobit)), 4),
                fault_penalty=round(pen / max(1, len(jobit)), 4), items_passed=len(passed),
                items_total=len(items), passed=len(passed) == len(items),
                fault_counts={c: sum(1 for f in F if f["kind"] == c) for c in CLASSES},
                failed=[i["id"] for i in items if not i["passed"]], items=items,
                briefs=sum(1 for e in s.J if e["kind"] in ("delegate", "solo")), reads=sum(1 for e in s.J if e["kind"] == "read"),
                recalls=sum(1 for e in s.J if e["kind"] == "recall"), desk_time=min(s.now, s.END))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    sc_path = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--scenario=")), None)
    r = grade(a[0] if a else ".", sc_path)
    print(json.dumps(r, indent=1))
