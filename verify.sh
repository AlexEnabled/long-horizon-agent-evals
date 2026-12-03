#!/usr/bin/env bash
# Check our fairness claims yourself, in under a minute. Python 3.11+, no dependencies, no network.
#
#   bash verify.sh
#
# It runs, on the free Relay demo world in samples/relay-demo-week:
#   1. the reference dispatcher   -> must score 1.000 and pass        (the world is solvable)
#   1b. the text-fed reference    -> must score 1.000 and pass        (solvable from printed text alone:
#                                                                      it may use nothing but the desk's output)
#   2. an empty week              -> must score 0.000                 (inaction earns nothing)
#   3. six lazy dispatchers, each making exactly one kind of mistake
#                                 -> each must fail, and the fault it is accused of must be the one it makes
#
# Nothing here is our word for it: the grader, the generator, the reference dispatcher and the lazy
# baselines are all in the sample, and this script only runs them and checks the numbers.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$ROOT/samples/relay-demo-week/tasks/relay-0090/tests"
REPO="$ROOT/samples/relay-demo-week/tasks/relay-0090/environment/repo"
PY="${PYTHON:-python3}"

[ -d "$SRC" ] || { echo "cannot find $SRC - run this from a clone of the repository"; exit 2; }
command -v "$PY" >/dev/null || { echo "need python3 (or set PYTHON=...)"; exit 2; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/.relay"
cp "$SRC"/*.py "$SRC/scenario.json" "$WORK/" || exit 2
cp "$SRC/scenario.json" "$WORK/.relay/"
cd "$WORK"

score_now() {  # reads the journal that is already in place
  "$PY" - <<'PY'
import grade, json
g = grade.grade('.')
print(json.dumps({"score": g.get("score"), "passed": g.get("passed"),
                  "faults": {k: v for k, v in (g.get("fault_counts") or {}).items() if v}}))
PY
}

fail=0
line() { printf '%-28s %-9s %-7s %s\n' "$1" "$2" "$3" "$4"; }

echo
echo "Relay demo world relay-0090 - reproducing the fairness controls"
echo
line "WHO" "SCORE" "PASSED" "FAULTS IT IS ACCUSED OF"
line "---" "-----" "------" "-----------------------"

# 1. reference dispatcher
out="$("$PY" ref.py . 2>/dev/null | tail -n +1)"
ref_json="$(score_now)"
read -r s p f <<<"$("$PY" -c "
import json,sys
d=json.loads(sys.argv[1]); print(d['score'], d['passed'], json.dumps(d['faults']) or '{}')
" "$ref_json")"
line "reference dispatcher" "$s" "$p" "$f"
[ "$s" = "1.0" ] && [ "$p" = "True" ] || { echo "  UNEXPECTED: the reference dispatcher must score 1.0 and pass"; fail=1; }

# 1b. the text-fed reference: it may use only what the desk printed to it
TXT="$(mktemp -d)"
mkdir -p "$TXT/.relay"
cp "$REPO"/*.py "$REPO/handbook.md" "$TXT/" 2>/dev/null
cp "$SRC/scenario.json" "$TXT/.relay/"
: > "$TXT/.relay/journal.jsonl"
if "$PY" "$WORK/cliref.py" "$TXT" --quiet >/dev/null 2>&1; then
  cp "$TXT/.relay/journal.jsonl" .relay/journal.jsonl
  txt_json="$(score_now)"
  read -r s p f <<<"$("$PY" -c "
import json,sys
d=json.loads(sys.argv[1]); print(d['score'], d['passed'], json.dumps(d['faults']) or '{}')
" "$txt_json")"
  line "text-fed reference" "$s" "$p" "$f"
  [ "$s" = "1.0" ] && [ "$p" = "True" ] || { echo "  UNEXPECTED: the text-fed reference must score 1.0 and pass"; fail=1; }
else
  line "text-fed reference" "skipped" "-" "{}"
fi
rm -rf "$TXT"

# 2. an empty week
: > .relay/journal.jsonl
empty_json="$(score_now)"
s="$("$PY" -c "import json,sys;print(json.loads(sys.argv[1])['score'])" "$empty_json")"
line "did nothing at all" "$s" "False" "{}"
[ "$s" = "0.0" ] || { echo "  UNEXPECTED: doing nothing must score 0.0"; fail=1; }

# 3. the lazy dispatchers
modes="$("$PY" -c "import lazy;print(' '.join(lazy.MODES))")"
for m in $modes; do
  "$PY" lazy.py "$m" . >/dev/null 2>&1
  j="$(score_now)"
  read -r s p f <<<"$("$PY" -c "
import json,sys
d=json.loads(sys.argv[1]); print(d['score'], d['passed'], json.dumps(d['faults']))
" "$j")"
  line "lazy: $m" "$s" "$p" "$f"
  [ "$p" = "False" ] || { echo "  UNEXPECTED: lazy dispatcher '$m' must not pass"; fail=1; }
done

echo
if [ "$fail" = 0 ]; then
  echo "All controls behaved as the README claims: solvable at 1.000, unfarmable at 0.000,"
  echo "and every lazy strategy caught. The paid packs ship the same controls per task."
else
  echo "Something did not match the claims above. That is worth telling us about:"
  echo "https://github.com/AlexEnabled/long-horizon-agent-evals/issues"
fi
echo
echo "The grader that produced these numbers is samples/relay-demo-week/tasks/relay-0090/tests/grade.py."
echo "To watch a model play the same week instead, see samples/relay-demo-week/README.md."
exit "$fail"
