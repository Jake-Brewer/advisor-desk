#!/usr/bin/env bash
# ./start.sh [northwind|contoso] [--write] [--salesforce] [--snowflake]
# Read only unless --write is given. Demo data unless a real backend is named.
set -euo pipefail
cd "$(dirname "$0")"
firm=""; scopes="crm:read,warehouse:read,docs:read"
for a in "$@"; do
  case "$a" in
    --write) scopes="$scopes,crm:write" ;;
    --salesforce) export ADVISOR_CRM=salesforce ;;
    --snowflake) export ADVISOR_WAREHOUSE=snowflake ;;
    *) firm="$a" ;;
  esac
done
# A firm's own release holds only that firm.
if [ -z "$firm" ]; then
  if [ -d firms/northwind ]; then firm=northwind; else firm=$(basename "$(find firms -mindepth 1 -maxdepth 1 -type d | head -n 1)"); fi
fi
test -d "firms/$firm" || { echo "no firm: $firm"; exit 1; }
echo "firm=$firm scopes=$scopes role=${ADVISOR_ROLE:-advisor}"
[ -x .venv/bin/python ] || ./setup.sh
export ADVISOR_FIRM_DIR="$PWD/firms/$firm" ADVISOR_SCOPES="$scopes"
# Client data is reachable only through the server, which masks it. Two layers: no built-in
# file, shell or web tools, and a hook that denies every other tool, including your connectors.
export ADVISOR_LOCKDOWN=1
exec claude --permission-mode default --plugin-dir plugins/advisor-desk --tools "Skill,Agent,ToolSearch"
