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
# Behave the same on any machine: none of the user's own settings, notes or cloud connectors.
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 ENABLE_CLAUDEAI_MCP_SERVERS=false
# Reads run without a prompt. save_note is left out, so a person is always asked.
d=mcp__plugin_advisor-desk_desk__
reads="${d}find_client,${d}get_client,${d}get_positions,${d}search_documents,${d}get_firm_rules"
exec claude --permission-mode default --setting-sources project,local --allowedTools "$reads" \
  --plugin-dir plugins/advisor-desk --tools "Skill,Agent,ToolSearch"
