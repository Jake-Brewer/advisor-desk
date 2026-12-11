#!/usr/bin/env python3
"""Add the two made-up households to your own Developer Edition org, or bring them up to date.

This is the only script here that writes to Salesforce. The connector itself only reads.
"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins" / "advisor-desk" / "server"))
import backends

HOUSEHOLDS = [
    {"Name": "Dana Sample Household", "AccountNumber": "C001",
     "Description": "Made-up practice client. Risk tolerance: moderate. Goal: retire at 62 in 2031; fund a "
                    "grandchild's college. Last meeting 2026-06-14: worried about market swings."},
    {"Name": "Lee Example Household", "AccountNumber": "C002",
     "Description": "Made-up practice client. Risk tolerance: conservative. Goal: income in retirement; keep "
                    "two years of cash. Last meeting 2026-09-02: selling a rental property next year."},
]


def main() -> None:
    crm = backends.SalesforceCRM()
    for house in HOUSEHOLDS:
        found = crm.query(f"SELECT Id FROM Account WHERE AccountNumber = '{house['AccountNumber']}'")
        url = f"{crm.base}/services/data/{backends.API}/sobjects/Account"
        headers = {"Authorization": f"Bearer {crm.token}"}
        if found:
            r = httpx.patch(f"{url}/{found[0]['Id']}", json=house, timeout=30, headers=headers)
        else:
            r = httpx.post(url, json=house, timeout=30, headers=headers)
        r.raise_for_status()
        print("updated:" if found else "added:", house["Name"])


if __name__ == "__main__":
    main()
