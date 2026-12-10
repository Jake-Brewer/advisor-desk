#!/usr/bin/env python3
"""Add the two made-up households to your own Developer Edition org, if they are not there.

This is the only script here that writes to Salesforce. The connector itself only reads.
"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "advisor-desk" / "server"))
import backends

HOUSEHOLDS = [
    {"Name": "Dana Sample Household", "AccountNumber": "C001",
     "Description": "Made-up practice client. Goal: retire in 2031. Last meeting: asked about market risk."},
    {"Name": "Lee Example Household", "AccountNumber": "C002",
     "Description": "Made-up practice client. Goal: college fund. Last meeting: new job."},
]


def main() -> None:
    crm = backends.SalesforceCRM()
    for house in HOUSEHOLDS:
        if crm.query(f"SELECT Id FROM Account WHERE AccountNumber = '{house['AccountNumber']}'"):
            print("already there:", house["Name"])
            continue
        r = httpx.post(f"{crm.base}/services/data/{backends.API}/sobjects/Account", json=house, timeout=30,
                       headers={"Authorization": f"Bearer {crm.token}"})
        r.raise_for_status()
        print("added:", house["Name"])


if __name__ == "__main__":
    main()
