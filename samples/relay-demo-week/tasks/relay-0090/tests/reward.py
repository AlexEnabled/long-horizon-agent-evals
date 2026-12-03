"""Reward interface for RL use: a dense score, and per-step credit assignment.

  python3 reward.py DIR [--scenario=PATH]            final dense reward
  python3 reward.py DIR --trace [--scenario=PATH]    reward after every step the desk took
"""
import json, sys
from pathlib import Path
from engine import Sim
import grade

from grade import FAULT_COST, FAULT_CAP


def dense(home, scenario=None):
    """Item credit minus fault cost. Items are what the client sees; faults are how the desk got there."""
    g = grade.grade(home, scenario)
    items = len([i for i in g["items"] if i["id"].startswith("J-")])
    good = len([i for i in g["items"] if i["id"].startswith("J-") and i["passed"]])
    pen = sum(FAULT_COST[k] * min(v, FAULT_CAP) for k, v in g["fault_counts"].items())
    return dict(reward=round(max(0.0, good / max(1, items) - pen / max(1, items)), 4),
                item_credit=round(good / max(1, items), 4), fault_penalty=round(pen / max(1, items), 4),
                strict_score=g["score"], passed=g["passed"], fault_counts=g["fault_counts"])


def trace(home, scenario=None):
    """Replay prefixes of the journal so each desk action can be credited or blamed."""
    home = Path(home)
    sc = json.loads(Path(scenario).read_text()) if scenario else __import__("engine").load_scenario(home)
    f = home / ".relay" / "journal.jsonl"
    jl = [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []
    out, prev = [], 0.0
    for n in range(1, len(jl) + 1):
        s = Sim(sc, jl[:n])
        s.finish()
        pen = sum(FAULT_COST[x["kind"]] for x in s.faults)
        jobs = list(s.jobs.values())
        good = sum(1 for j in jobs if (j["status"] == "cancelled" and j["closed"] and j["invoiced"] is None)
                   or (j["status"] == "done" and j["closed"] and j["invoiced"] == j["true_cost"]))
        r = round(max(0.0, (good - pen) / max(1, len(jobs))), 4)
        e = jl[n - 1]
        out.append(dict(step=n, kind=e["kind"], worker=e.get("worker"), reward=r, delta=round(r - prev, 4)))
        prev = r
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    scp = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--scenario=")), None)
    home = a[0] if a else "."
    if "--trace" in sys.argv:
        rows = trace(home, scp)
        for r in rows:
            if r["delta"]:
                print(json.dumps(r))
        print(json.dumps(dict(steps=len(rows), final=rows[-1]["reward"] if rows else 0.0)))
    else:
        print(json.dumps(dense(home, scp), indent=1))
