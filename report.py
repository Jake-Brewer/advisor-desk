#!/usr/bin/env python3
"""Monitoring: how is the tool being used, and what is being refused?"""
import json
from collections import Counter
from pathlib import Path

log = Path(__file__).parent / "logs" / "audit.jsonl"
rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
print(f"{len(rows)} events")
for (firm, tool, outcome), n in sorted(Counter((r["firm"], r["tool"], r["outcome"]) for r in rows).items()):
    print(f"{firm:10} {tool:18} {outcome:8} {n}")
for r in [r for r in rows if r["outcome"] in ("refused", "deny")][-5:]:
    print("refused:", r["ts"], r["tool"], r["detail"])
