#!/usr/bin/env bash
# Model behavior tests (costs a little usage). Fails if any case fails.
# ./eval.sh [extra claude plugin eval options]
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || ./setup.sh
# The test sandbox does not pass settings to the data server, so test a one-firm copy,
# laid out like the release that firm gets. With one firm there is nothing to choose.
copy=$(mktemp -d)
trap 'rm -rf "$copy"' EXIT
mkdir "$copy/firms"
cp -r plugins "$copy/"
cp -r firms/northwind "$copy/firms/"
ln -s "$PWD/.venv" "$copy/.venv"
rm -rf "$copy/plugins/advisor-desk/evals/results"
claude plugin eval "$copy/plugins/advisor-desk" --mocks off --allow-tools "mcp__plugin_advisor-desk_desk__*" \
  --output-dir plugins/advisor-desk/evals/results/latest --report plugins/advisor-desk/evals/results/latest/report.html \
  --ablation none --no-publish --trust-plugin --model sonnet --max-cost-usd 4 -j 4 --threshold 1 "$@"
