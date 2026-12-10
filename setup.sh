#!/usr/bin/env bash
# One-time setup: a project Python with the libraries in requirements.txt.
# A project Python also works inside the plugin eval sandbox, which changes HOME.
set -euo pipefail
cd "$(dirname "$0")"
if command -v uv >/dev/null; then
  [ -x .venv/bin/python ] || uv venv --quiet .venv
  uv pip install --quiet --python .venv/bin/python -r requirements.txt
else
  [ -x .venv/bin/python ] || python3 -m venv .venv
  .venv/bin/python -m pip install --quiet -r requirements.txt
fi
.venv/bin/python -c 'import mcp, httpx, jwt, cryptography'
echo "setup ok"
