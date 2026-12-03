#!/bin/bash
set -uo pipefail
mkdir -p /logs/verifier /tmp/grade
cp /tests/test_bank.py /tests/grade.py /tests/spec.json /tmp/grade/
cd /tmp/grade
python3 -I grade.py || echo 0 > /logs/verifier/reward.txt
