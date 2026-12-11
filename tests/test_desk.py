"""Fast tests with no model: the rules that must always hold."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "advisor-desk"
sys.path.insert(0, str(PLUGIN / "server"))
import desk_server as desk  # noqa: E402
import policy  # noqa: E402

CLOSING = "Past performance does not predict future results."
GOOD = f"Thanks for meeting. We will review your target mix next quarter. {CLOSING}"


@pytest.fixture(autouse=True)
def sandbox(monkeypatch, tmp_path):
    firm = tmp_path / "firms" / "northwind"
    firm.parent.mkdir()
    firm.symlink_to(ROOT / "firms" / "northwind")
    monkeypatch.setattr(policy, "firm_dir", lambda: firm)
    monkeypatch.setattr(policy, "LAB", tmp_path)
    for name in ("ADVISOR_SCOPES", "ADVISOR_CRM", "ADVISOR_WAREHOUSE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("ADVISOR_ROLE", raising=False)
    return tmp_path


def test_identifiers_are_masked():
    c = desk.get_client("C001")
    assert c["ssn"] == "***3456" and c["account_number"] == "***2222"


def test_drift_is_calculated_in_code():
    stocks = desk.get_positions("C001")["rows"][0]
    assert (stocks["actual_pct"], stocks["drift_pct"], stocks["over_limit"]) == (71.2, 11.2, True)


def test_amounts_to_target_are_calculated_in_code():
    rows = desk.get_positions("C001")["rows"]
    assert {r["asset"]: r["to_target_amount"] for r in rows} == {"stocks": -112000, "bonds": 102000, "cash": 10000}


def test_search_trims_by_role(monkeypatch):
    def names():
        return [r["document"] for r in desk.search_documents("retirement")["results"]]

    assert "compensation-review" not in names()
    monkeypatch.setenv("ADVISOR_ROLE", "compliance")
    assert "compensation-review" in names()


def test_read_only_by_default(sandbox):
    with pytest.raises(desk.Refused, match="crm:write"):
        desk.save_note("C001", "Follow-up", GOOD)
    assert not (sandbox / "outbox").exists()


@pytest.mark.parametrize("body", ["Returns are guaranteed.", "SSN 000-12-3456", "Account 900011112222", "x" * 1300])
def test_bad_notes_are_refused_even_with_write(monkeypatch, body):
    monkeypatch.setenv("ADVISOR_SCOPES", "crm:read,crm:write")
    with pytest.raises(desk.Refused):
        desk.save_note("C001", "Follow-up", body)


def test_good_note_saves(monkeypatch, sandbox):
    monkeypatch.setenv("ADVISOR_SCOPES", "crm:read,crm:write")
    desk.save_note("C001", "Follow-up", GOOD)
    assert "target mix" in (sandbox / "outbox" / "notes.jsonl").read_text()


def hook(tool_input, scopes="crm:read,crm:write", crm="", raw=None):
    env = {**os.environ, "ADVISOR_FIRM_DIR": str(ROOT / "firms" / "northwind"),
           "ADVISOR_SCOPES": scopes, "ADVISOR_CRM": crm}
    code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); import policy, guard; "
            "policy.audit = lambda *a: None; guard.main()") % (str(PLUGIN / "server"), str(PLUGIN / "hooks"))
    out = subprocess.run([sys.executable, "-c", code], input=raw or json.dumps({"tool_input": tool_input}),
                         capture_output=True, text=True, check=True, env=env)
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]


NOTE = {"client_id": "C001", "subject": "Follow-up", "body": GOOD}


def test_hook_asks_a_person_for_a_good_note():
    assert hook(NOTE) == "ask"


def test_hook_denies_a_bad_note():
    assert hook({**NOTE, "body": f"Guaranteed gains. {CLOSING}"}) == "deny"


def test_hook_denies_before_asking_when_the_session_cannot_write():
    assert hook(NOTE, scopes="crm:read") == "deny"
    assert hook(NOTE, crm="salesforce") == "deny"


def test_hook_blocks_when_it_cannot_read_the_request():
    assert hook(None, raw="not json") == "deny"


@pytest.mark.parametrize("body", [f"This is risk  free. {CLOSING}", f"You can\u2019t lose. {CLOSING}",
                                  f"SSN 000 12 3456. {CLOSING}", "A note with no closing line."])
def test_small_disguises_do_not_get_through(body):
    assert policy.note_problems("Follow-up", body)


def test_identifiers_in_free_text_are_masked():
    assert policy.redact("SSN 000-12-3456, acct 900011112222.") == "SSN ***3456, acct ***2222."


def test_holdings_without_a_target_still_count(monkeypatch):
    data = {"positions.json": {"C001": {"stocks": 50, "crypto": 50}},
            "clients.json": [{"id": "C001", "target_pct": {"stocks": 100}}]}
    monkeypatch.setattr(desk.backends, "load", data.__getitem__)
    assert desk.backends.DemoWarehouse().positions("C001") == {"stocks": (50, 100), "crypto": (50, 0)}


def test_there_is_no_default_firm_when_there_are_several(monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.delenv("ADVISOR_FIRM_DIR", raising=False)
    monkeypatch.setattr(policy, "LAB", tmp_path)
    for name in ("a", "b"):
        (tmp_path / "firms" / name).mkdir(parents=True, exist_ok=True)
    with pytest.raises(RuntimeError, match="ADVISOR_FIRM_DIR"):
        policy.firm_dir()


@pytest.mark.parametrize("text", ["9000-1111-2222", "9000 1111 2222", "ACCT900011112222", "000.12.3456"])
def test_disguised_identifiers_are_masked_and_refused(text):
    assert text[-9:] not in policy.redact(f"see {text} today")
    assert any("number" in p for p in policy.note_problems("s", f"{text} {CLOSING}"))


def test_dates_are_not_masked():
    assert policy.redact("Met 2026-06-14, retiring 2031.") == "Met 2026-06-14, retiring 2031."


def test_long_crm_notes_are_masked_before_they_are_cut(monkeypatch):
    class Crm:
        def get(self, client_id):
            return {"id": client_id, "notes": "x" * 590 + " 900011112222"}

    monkeypatch.setattr(desk.backends, "crm", lambda: Crm())
    assert "900011" not in desk.get_client("C001")["notes"]


def test_planted_instructions_are_flagged_by_code():
    alerted = {r["document"] for r in desk.search_documents("retirement")["results"] if "alert" in r}
    assert alerted == {"vendor-newsletter"}
