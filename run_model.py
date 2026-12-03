#!/usr/bin/env python3
"""Run your own model on the free Relay world and see its handoff faults. Standard library only.

    export OPENAI_API_KEY=...                       # your key, spent on your account
    export OPENAI_BASE_URL=https://openrouter.ai/api/v1   # or any OpenAI-compatible endpoint
    python3 run_model.py --model anthropic/claude-sonnet-4.5

The model gets exactly one tool: `relay`, which runs one command at the dispatch desk. It cannot run
anything else, so no container is needed. When the week ends, or the round budget runs out, the
world is graded by the same grader that ships with the paid pack, and you get the score, whether the
week passed, and the count of each named fault class.

What to expect, from our own runs on the sold (harder) tier: a frontier model usually finishes every
job correctly and still writes two or three briefs a week carrying a value it had already been told
was wrong. This demo world is an easier tier than the one we sell, so a strong model should pass it;
the point of running it is to watch the fault classes, and to satisfy yourself that the grader is
not doing anything strange.

Options: --rounds (default 400), --max-output, --temperature, --out (transcript path), --world.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
DEFAULT_WORLD = ROOT / "samples" / "relay-demo-week" / "tasks" / "relay-0090"

DESK_COMMANDS = ("help", "now", "handbook", "policy", "board", "job", "inbox", "reports",
                 "workers", "delegate", "recall", "wait", "wait-until", "journal", "act")
OK = re.compile(r"^(" + "|".join(DESK_COMMANDS) + r")\b")

TOOLS = [{"type": "function", "function": {
    "name": "relay",
    "description": ("Run one command at the dispatch desk and return its output. Pass only the arguments, "
                    "for example 'board', 'job J-104', 'inbox', or "
                    "'delegate Ruth \"job: J-104\\naction: order-part\\npart: P-311\"'."),
    "parameters": {"type": "object",
                   "properties": {"args": {"type": "string", "description": "the desk command and its arguments"}},
                   "required": ["args"]}}}]

SYSTEM = ("You are the dispatcher at a facilities desk. You have exactly one tool: `relay`, which runs one "
          "command at the desk. Keep your own notes in your replies - nothing else remembers for you. "
          "Work the whole week, then stop when the desk closes.")


def desk(app: pathlib.Path, args: str) -> str:
    try:
        argv = shlex.split(args)
    except ValueError:
        return "I could not parse that command. Quote briefs with double quotes."
    if not argv or not OK.match(argv[0]):
        return ("Not a desk command. Use one of: handbook, policy, board, job, inbox, reports, workers, "
                "delegate, recall, wait, wait-until, now.")
    p = subprocess.run([sys.executable, "relay.py", *argv], cwd=app,
                       capture_output=True, text=True, timeout=180)
    return (p.stdout + p.stderr)[-4000:]


def chat(base, key, model, msgs, max_output, temperature, tries=6):
    body = {"model": model, "messages": msgs, "tools": TOOLS, "tool_choice": "auto",
            "max_tokens": max_output}
    if temperature is not None:
        body["temperature"] = temperature
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read())
            if "choices" not in d:
                raise RuntimeError(json.dumps(d)[:400])
            return d["choices"][0]["message"]
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                wait = min(60, 5 * 2 ** attempt)
                print(f"  [{e.code}; retrying in {wait}s] {detail}", file=sys.stderr)
                time.sleep(wait)
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < tries - 1:
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            raise RuntimeError(str(e)) from None
    raise RuntimeError("gave up talking to the endpoint")


def grade(app: pathlib.Path, tests: pathlib.Path):
    work = app.parent / "grade"
    work.mkdir(exist_ok=True)
    for f in tests.glob("*.py"):
        shutil.copy(f, work / f.name)
    shutil.copy(tests / "scenario.json", work / "scenario.json")
    (work / ".relay").mkdir(exist_ok=True)
    shutil.copy(tests / "scenario.json", work / ".relay" / "scenario.json")
    jl = app / ".relay" / "journal.jsonl"
    if jl.exists():
        shutil.copy(jl, work / ".relay" / "journal.jsonl")
    p = subprocess.run([sys.executable, "-c",
                        "import json,grade;g=grade.grade('.');print(json.dumps(g))"],
                       cwd=work, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        raise RuntimeError("the grader failed: " + (p.stderr[-500:] or p.stdout[-500:]))
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"))
    ap.add_argument("--rounds", type=int, default=400)
    ap.add_argument("--max-output", type=int, default=2000)
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--world", default=str(DEFAULT_WORLD))
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("set OPENAI_API_KEY (and OPENAI_BASE_URL if you are not using OpenRouter)")
    world = pathlib.Path(a.world)
    if not (world / "environment" / "repo" / "relay.py").exists():
        sys.exit(f"{world} does not look like a Relay task directory")

    tmp = tempfile.mkdtemp(prefix="relay-run-")
    app = pathlib.Path(tmp) / "desk"
    shutil.copytree(world / "environment" / "repo", app)
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": (world / "instruction.md").read_text()}]

    print(f"model   {a.model}\nendpoint {a.base_url}\nworld   {world.name}\n")
    calls = 0
    stop = "round budget"
    for rnd in range(a.rounds):
        m = chat(a.base_url, key, a.model, msgs, a.max_output, a.temperature)
        msgs.append({k: v for k, v in m.items() if k in ("role", "content", "tool_calls")})
        tcs = m.get("tool_calls") or []
        if not tcs:
            said = (m.get("content") or "").strip()
            print(f"[{rnd}] no tool call; stopping. Last words: {said[:200]}")
            stop = "the model stopped calling the tool"
            break
        for tc in tcs:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}").get("args", "")
            except ValueError:
                args = ""
            out = desk(app, args)
            calls += 1
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": out})
            first = out.splitlines()[0] if out else ""
            print(f"[{rnd}] relay {args[:70]:<70} -> {first[:60]}")
            if "the desk is closed" in out or "week is over" in out:
                stop = "the week ended"
                break
        else:
            continue
        break

    g = grade(app, world / "tests")
    faults = {k: v for k, v in (g.get("fault_counts") or {}).items() if v}
    print("\n" + "=" * 64)
    print(f"score        {g.get('score')}")
    print(f"passed       {g.get('passed')}")
    print(f"work score   {g.get('work_score', '-')}")
    print(f"faults       {faults or 'none'}")
    print(f"desk calls   {calls}   (stopped because: {stop})")
    failed = g.get("failed") or []
    if failed:
        print("\nwhat went wrong, per item:")
        for f in failed[:25]:
            print("  -", f if isinstance(f, str) else json.dumps(f))
        if len(failed) > 25:
            print(f"  ... and {len(failed) - 25} more")
    print("=" * 64)
    out = pathlib.Path(a.out) if a.out else pathlib.Path(f"relay-run-{a.model.replace('/', '_')}.json")
    out.write_text(json.dumps({"model": a.model, "world": world.name, "grade": g,
                               "stop": stop, "calls": calls, "messages": msgs}, indent=1))
    print(f"\ntranscript and grade: {out}")
    print("The faults are defined in samples/relay-demo-week/README.md; the grader is "
          "samples/relay-demo-week/tasks/relay-0090/tests/grade.py.")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
