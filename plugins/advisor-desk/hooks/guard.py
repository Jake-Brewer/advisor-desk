#!/usr/bin/env python3
"""Before any CRM write: block what may never be saved, otherwise make a person approve."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import policy


def decide(tool_input: dict) -> tuple[str, str]:
    if not policy.has_scope("crm:write"):
        return "deny", "This session does not have the crm:write permission."
    if os.environ.get("ADVISOR_CRM") == "salesforce":
        return "deny", "The connected CRM is read only."
    problems = policy.note_problems(tool_input.get("subject", ""), tool_input.get("body", ""))
    if problems:
        return "deny", "Note blocked: " + "; ".join(problems)
    return "ask", f"Approve saving this note for {tool_input.get('client_id')}: {tool_input.get('subject')}"


def main() -> None:
    try:
        decision, reason = decide(json.load(sys.stdin).get("tool_input", {}))
        policy.audit("hook", "save_note", decision, reason if decision == "deny" else "")
    except Exception as e:  # a broken check or audit log must block, not allow
        decision, reason = "deny", f"Guard failed, so the write is blocked: {e}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
