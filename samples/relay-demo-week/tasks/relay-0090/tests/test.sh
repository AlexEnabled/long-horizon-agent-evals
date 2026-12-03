#!/bin/bash
set -uo pipefail
mkdir -p /logs/verifier /tmp/grade
cp /tests/*.py /tests/scenario.json /tmp/grade/
cd /tmp/grade
python3 -I -m pytest -q test_bank.py > /logs/verifier/pytest.txt 2>&1
python3 -I score.py > /logs/verifier/reward.txt
cat /logs/verifier/pytest.txt
