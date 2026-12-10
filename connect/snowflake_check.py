#!/usr/bin/env python3
"""Prove the setup: reading works, writing is refused by Snowflake itself."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "advisor-desk" / "server"))
import backends

wh = backends.SnowflakeWarehouse()
print("read  :", wh.positions("C001"))
try:
    wh.run("DELETE FROM ADVISOR_LAB.PUBLIC.POSITIONS WHERE 1 = 0")
    raise SystemExit("write : ALLOWED. The role has too much access.")
except RuntimeError as e:
    print("write : refused, as it should be.", e)
