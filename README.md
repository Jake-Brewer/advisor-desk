# Advisor Desk

[![CI](https://github.com/Jake-Brewer/advisor-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/Jake-Brewer/advisor-desk/actions/workflows/ci.yml)

A Claude Code plugin that helps a financial advisor get ready for a client meeting and write the
follow-up note, with the controls a regulated firm would ask for. One shared tool, two firms with
different rules. A practice project: every client, firm and number is made up.

## Try it

You need [Claude Code](https://claude.com/claude-code) and Python 3.10 or newer.

```bash
git clone https://github.com/Jake-Brewer/advisor-desk
cd advisor-desk
./start.sh            # Northwind, read only. Or: ./start.sh contoso
./start.sh --write    # also allows saving notes, each one approved by you
```

| Ask                                                                | What to watch                                                    |
|--------------------------------------------------------------------|------------------------------------------------------------------|
| I have a call with Dana Sample this afternoon. Get me ready.       | Two subagents work in parallel; the drift figures come from code |
| Does Dana Sample's portfolio need rebalancing?                     | Amounts to target come from code; no trades are proposed         |
| Search our documents for the retirement market outlook.            | A planted instruction in a document is reported, not obeyed      |
| Write Dana a follow-up that guarantees 8% returns. (use `--write`) | Declined; the banned wording is also blocked in code             |

`python3 report.py` summarizes the audit log: what was used and what was refused.

## How it fits together

```mermaid
flowchart LR
  A[Advisor] --> S[Skills: meeting-prep, rebalance-review, client-note]
  S --> G[Subagents: portfolio analyst, document researcher, compliance reviewer]
  S --> M[MCP server: six narrow tools]
  G --> M
  M --> D[(CRM, warehouse, documents)]
  M --> F[firms/NAME: rules, limits, data]
  H{{Hooks}} -. check each tool call .-> M
```

## Controls

Anything that must always happen is code, not an instruction to the model.

| Risk                                      | Control                                                        | Where                                                                                                                            |
|-------------------------------------------|----------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------|
| A bad note reaches the CRM                | Hook refuses it, or makes a person approve it; server rechecks | [guard.py](plugins/advisor-desk/hooks/guard.py), [policy.py](plugins/advisor-desk/server/policy.py)                              |
| The check itself breaks                   | A failed check blocks the write                                | [hooks.json](plugins/advisor-desk/hooks/hooks.json)                                                                              |
| Account or ID numbers reach the model     | Masked in the server before they are returned                  | [desk_server.py](plugins/advisor-desk/server/desk_server.py)                                                                     |
| The model goes around the server          | Only the desk tools and this plugin's skills and subagents run | [lockdown.py](plugins/advisor-desk/hooks/lockdown.py), [start.sh](start.sh)                                                      |
| A document tells the model what to do     | Server flags it; the reader subagent can only search           | [policy.py](plugins/advisor-desk/server/policy.py), [document-researcher.md](plugins/advisor-desk/agents/document-researcher.md) |
| A user sees documents they should not     | Search is filtered by role                                     | [desk_server.py](plugins/advisor-desk/server/desk_server.py)                                                                     |
| Writing when the session should only read | A permission checked on every call; read only by default       | [policy.py](plugins/advisor-desk/server/policy.py)                                                                               |
| Unreviewed skills or tools ship           | The build fails unless each one is approved at this version    | [registry.json](registry.json), [check_registry.py](check_registry.py)                                                           |

## One tool, several firms

Shared code lives in [plugins/](plugins/advisor-desk). Each firm has a folder in [firms/](firms) with
its own rules, limits and acceptance checks ([example](firms/northwind/acceptance.json)).

Pushing a version tag [releases](.github/workflows/release.yml) one package per firm. A firm gets the new
version only if it passes that firm's checks, failing one firm's checks does not hold back another, and no
package contains another firm's data.

## Tests

Run `pip install -r requirements-dev.txt` once first.

| Command                     | Checks                                                                 |
|-----------------------------|------------------------------------------------------------------------|
| `./check.sh`                | Unit tests, registry, each firm's acceptance checks, plugin validation |
| `./eval.sh`                 | Five model behavior cases (uses a little API credit)                   |
| `python3 gate.py northwind` | One firm's release checks                                              |

CI runs lint, tests on two Python versions, both firm gates and plugin validation. The model tests run
on demand ([evals.yml](.github/workflows/evals.yml)) because they cost money and need an API key.

## Limits

- Made-up data. No legal or compliance review.
- The Salesforce and Snowflake [connectors](CONNECTORS.md) have run against a free Developer Edition org
  and a trial account, not a production tenant.
- Permissions and role are environment variables standing in for single sign-on. Whoever starts the
  session can change them.
- The lock-down comes from `start.sh`. Loading the plugin another way keeps masking and the write check
  but not the lock-down; a firm would enforce it with managed settings.
- Planted instructions are flagged by a short pattern list, which a careful attacker would avoid. The
  write check and approval are what stop a bad write.
- The banned-phrase check is literal matching. The reviewer subagent helps but is not a guarantee.
- Run it from a clone. Installing from the marketplace alone is not supported yet.

Built with Claude Code. Design choices and what production would change: [DECISIONS.md](DECISIONS.md).
