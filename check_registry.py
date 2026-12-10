#!/usr/bin/env python3
"""Governance gate: every skill, agent and tool on disk must be registered and approved."""
import ast
import json
import sys
from pathlib import Path

root = Path(__file__).parent
plugin = root / "plugins" / "advisor-desk"
on_disk = {("skill", p.parent.name) for p in plugin.glob("skills/*/SKILL.md")}
on_disk |= {("agent", p.stem) for p in plugin.glob("agents/*.md")}


def tool_names(source: str) -> set[str]:
    """Every function decorated with mcp.tool, sync or async, under the name the model sees."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in node.decorator_list:
                if isinstance(d, ast.Call) and ast.unparse(d.func) == "mcp.tool":
                    given = [k.value.value for k in d.keywords if k.arg == "name"]
                    names.add(given[0] if given else node.name)
    return names


on_disk |= {("tool", n) for n in tool_names((plugin / "server" / "desk_server.py").read_text())}
registry = json.loads((root / "registry.json").read_text())
approved = {(a["kind"], a["name"]) for a in registry if a["approved"]}
version = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text())["version"]
stale = sorted(a["name"] for a in registry if a["version"] != version)

for kind, name in sorted(on_disk - approved):
    print(f"NOT APPROVED: {kind} {name}")
for kind, name in sorted(approved - on_disk):
    print(f"REGISTERED BUT MISSING: {kind} {name}")
print(f"{len(on_disk & approved)} of {len(on_disk)} assets approved")
for name in stale:
    print(f"APPROVED FOR ANOTHER VERSION: {name} (plugin is {version})")
sys.exit(0 if on_disk == approved and not stale else 1)
