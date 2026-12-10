#!/usr/bin/env bash
# Run before sharing a new version. No model calls, no cost.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pytest -q tests
python3 check_registry.py
for firm in firms/*/; do python3 gate.py "$(basename "$firm")"; done
claude plugin validate plugins/advisor-desk
claude plugin validate .
