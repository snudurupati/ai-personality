#!/usr/bin/env bash
# Offline rehearsal for the whole pipeline: venv, deps, tests, and a full
# mock run (no network). If this passes, the plumbing is sound and the only
# unknown left is your model. Point config.yaml at your servers after that.
set -euo pipefail
cd "$(dirname "$0")"

echo "== venv"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt -r requirements-dev.txt

echo "== tests"
.venv/bin/python -m pytest tests/ -q

echo "== mock pipeline (no network)"
make run-a run-b judge analyze MOCK=1

echo
echo "== results/report.md"
cat results/report.md

echo
echo "Mock rehearsal complete. For real runs: cp -n config.example.yaml" \
     "config.yaml, edit the server URLs, then make run-a run-b judge analyze."
