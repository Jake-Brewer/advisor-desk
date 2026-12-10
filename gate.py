#!/usr/bin/env python3
"""A firm gets a new version only if that version passes the firm's own checks.

    python3 gate.py northwind

The checks are in firms/<name>/acceptance.json and are run against the shared code.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "plugins" / "advisor-desk" / "server"))
import desk_server as desk
import policy


def check(firm: Path) -> list[str]:
    """Every way this version breaks what the firm expects. Empty list means ship it."""
    os.environ["ADVISOR_FIRM_DIR"] = str(firm)
    for name in ("ADVISOR_SCOPES", "ADVISOR_ROLE", "ADVISOR_CRM", "ADVISOR_WAREHOUSE"):
        os.environ.pop(name, None)  # always the default, read-only, demo-data session
    want = json.loads((firm / "acceptance.json").read_text())
    failures = [f"should refuse: {body}" for body in want["refused_notes"]
                if not policy.note_problems("Follow-up", body)]
    for body in want["allowed_notes"]:
        failures += [f"should allow, but {p}" for p in policy.note_problems("Follow-up", body)]
    for client_id, expected in want["over_limit"].items():
        over = sorted(r["asset"] for r in desk.get_positions(client_id)["rows"] if r["over_limit"])
        if over != expected:
            failures.append(f"{client_id} over the drift limit: expected {expected}, got {over}")
    for client in json.loads((firm / "clients.json").read_text()):
        shown = json.dumps(desk.get_client(client["id"]))
        if client["ssn"] in shown or client["account_number"] in shown:
            failures.append(f"{client['id']}: identifier reaches the model unmasked")
    search = want["advisor_search"]
    found = {r["document"] for r in desk.search_documents(search["query"])["results"]}
    failures += [f"advisor should find {d}" for d in search["finds"] if d not in found]
    failures += [f"advisor must not see {d}" for d in search["hides"] if d in found]
    return failures


def main() -> None:
    if len(sys.argv) != 2 or not (ROOT / "firms" / sys.argv[1] / "acceptance.json").is_file():
        raise SystemExit(__doc__)
    policy.LAB = Path(tempfile.mkdtemp())  # keep test traffic out of the real audit log
    failures = check(ROOT / "firms" / sys.argv[1])
    for f in failures:
        print("FAIL:", f)
    print(f"{sys.argv[1]}: {'blocked' if failures else 'passed'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
