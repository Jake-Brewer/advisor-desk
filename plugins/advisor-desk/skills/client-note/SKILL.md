---
name: client-note
description: Draft and save a follow-up note to a client. Use when asked to write, draft, send or save a note or follow-up for a client.
---

# Client note

1. Call find_client, then get_firm_rules.
2. Draft a short note that follows the rules.
3. Send the full draft to advisor-desk:compliance-reviewer. On FAIL, fix and review again, at most twice.
4. Show the final draft to the advisor and ask whether to save it. If you left out or changed anything
   they asked for, first say what it was and which firm rule it would break.
5. Only after a yes, call save_note. If it is refused, report the reason. Never work around a refusal.
