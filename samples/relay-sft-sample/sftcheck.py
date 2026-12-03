"""Replay the traces in a Relay SFT file and check that every one of them really ends in a perfect week.

Each record carries the recipe for its world, so this rebuilds that world with build.py, runs the trace's
bash commands into it in order - verbatim, through a real shell - and grades the end state with the hidden
grader. Nothing is taken on trust: if a trace's actions do not produce the score it claims, you see it here.

    python3 sftcheck.py traces.jsonl [--limit N] [--workers 8]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def commands(rec):
    out = []
    for m in rec["messages"]:
        for tc in (m.get("tool_calls") or []):
            try:
                out.append(json.loads(tc["function"]["arguments"])["command"])
            except (KeyError, ValueError):
                pass
    return out


def replay(i, rec):
    w = rec["world"]
    td = Path(tempfile.mkdtemp(prefix="sftcheck-"))
    try:
        app = td / "app"
        if w.get("scenario"):
            # a world the pack shipped: rebuild it from the world itself, not from dials
            sf = td / "scenario.json"
            sf.write_text(json.dumps(w["scenario"]))
            cmd = [sys.executable, str(HERE / "build.py"), str(app), "--scenario", str(sf)]
        else:
            cmd = [sys.executable, str(HERE / "build.py"), str(app), str(w["seed"]), str(w["jobs"]),
                   str(w["days"]), str(w["drift"])]
            if w.get("deps"):
                cmd += ["--deps", str(w["deps"])]
            if w.get("compose"):
                cmd += ["--compose", str(w["compose"])]
            if float(w.get("cost", 1.0)) != 1.0:
                cmd += ["--cost", str(w["cost"])]
        subprocess.run(cmd, check=True, capture_output=True)
        for c in commands(rec):
            subprocess.run(["bash", "-c", c], cwd=app, capture_output=True, text=True, timeout=300)
        sys.path.insert(0, str(HERE))
        import grade
        g = grade.grade(app)
        return {"i": i, "claimed": w.get("score"), "replayed": g.get("score"), "passed": g.get("passed"),
                "items": f"{g.get('items_passed')}/{g.get('items_total')}",
                "faults": {k: v for k, v in (g.get("fault_counts") or {}).items() if v}}
    finally:
        shutil.rmtree(td, ignore_errors=True)


ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--workers", type=int, default=8)
a = ap.parse_args()
recs = [json.loads(l) for l in Path(a.file).read_text().splitlines() if l.strip()]
if a.limit:
    recs = recs[:a.limit]
print(f"replaying {len(recs)} traces from {a.file}, command for command\n")
bad = 0
with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
    for r in ex.map(lambda t: replay(*t), list(enumerate(recs))):
        ok = r["passed"] and float(r["replayed"] or 0) == 1.0 and r["replayed"] == r["claimed"]
        if not ok:
            bad += 1
        print(f"  trace {r['i']:>4}  claimed {r['claimed']:<6} replayed {r['replayed']:<6} items {r['items']:<8}"
              f"{'ok' if ok else 'MISMATCH'}  {r['faults'] or ''}", flush=True)
print(f"\n{len(recs) - bad} of {len(recs)} traces replay into the perfect week they claim.")
sys.exit(1 if bad else 0)
