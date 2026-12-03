#!/usr/bin/env bash
# Harbor verifier entrypoint. grade.py writes /logs/verifier/reward.json.
set -uo pipefail
mkdir -p /logs/verifier
python /tests/grade.py
