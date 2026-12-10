#!/usr/bin/env python3
"""In a locked-down session (start.sh), allow only the desk tools and this plugin's own skills and subagents.

An allow list, because a user's other connectors can include file readers, shells and browsers
that would reach client data without the masking. Applies to subagents too.
"""
import json
import sys

DESK = "mcp__plugin_advisor-desk_desk__"
OURS = "advisor-desk:"


def allowed(tool: str, tool_input: dict) -> bool:
    if tool.startswith(DESK) or tool == "ToolSearch":  # ToolSearch only loads tool descriptions
        return True
    if tool == "Skill":
        return str(tool_input.get("skill", "")).startswith(OURS)
    if tool in ("Agent", "Task"):
        return str(tool_input.get("subagent_type", "")).startswith(OURS)
    return False


def main() -> None:
    call = json.load(sys.stdin)
    tool = call["tool_name"]
    if not allowed(tool, call.get("tool_input") or {}):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"{tool} is not available in an Advisor Desk session."}}))


if __name__ == "__main__":
    main()
