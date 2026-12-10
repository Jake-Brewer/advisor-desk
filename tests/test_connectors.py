"""Connector rules, tested offline with a fake network. No accounts needed."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins" / "advisor-desk" / "server"))
sys.path.insert(0, str(ROOT / "connect"))
import backends  # noqa: E402
import desk_server as desk  # noqa: E402
import policy  # noqa: E402
import salesforce_login  # noqa: E402
import snowflake_setup  # noqa: E402

ACCOUNT_ID = "001000000000001AAA"


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        assert self.status_code < 400


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(policy, "LAB", tmp_path)
    for name in ("ADVISOR_SCOPES", "ADVISOR_CRM", "ADVISOR_WAREHOUSE", "ADVISOR_FIRM_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ADVISOR_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ADVISOR_FIRM_DIR", str(ROOT / "firms" / "northwind"))
    (tmp_path / "salesforce.json").write_text(json.dumps(
        {"login_url": "https://login.example", "client_id": "id", "refresh_token": "r"}))


@pytest.fixture
def salesforce(monkeypatch):
    sent = []
    row = {"Id": ACCOUNT_ID, "Name": "Dana Sample Household", "AccountNumber": "C001"}

    def post(url, **kw):
        return Reply({"access_token": "t", "instance_url": "https://org.example"})

    def get(url, params, **kw):
        sent.append(params["q"])
        return Reply({"records": [row]})

    monkeypatch.setenv("ADVISOR_CRM", "salesforce")
    monkeypatch.setattr(backends.httpx, "post", post)
    monkeypatch.setattr(backends.httpx, "get", get)
    return sent


def test_a_rotated_refresh_token_is_saved_for_next_time(monkeypatch, tmp_path):
    sent = []

    def post(url, data, **kw):
        sent.append(data["refresh_token"])
        return Reply({"access_token": "t", "instance_url": "https://org.example", "refresh_token": f"r{len(sent)}"})

    monkeypatch.setattr(backends.httpx, "post", post)
    backends.SalesforceCRM()._login()
    backends.SalesforceCRM()._login()
    assert sent == ["r", "r1"]
    saved = tmp_path / "salesforce.json"
    assert json.loads(saved.read_text())["refresh_token"] == "r2"
    assert saved.stat().st_mode & 0o777 == 0o600


def test_a_quote_in_a_name_cannot_change_the_query(salesforce):
    desk.find_client("x' OR Name != '")
    assert "x\\' OR Name != \\'" in salesforce[0]


def test_a_made_up_record_id_is_refused(salesforce):
    with pytest.raises(desk.Refused):
        desk.get_client("1' OR '1'='1")
    assert salesforce == []


def test_salesforce_client_joins_to_warehouse_positions(salesforce):
    assert desk.get_positions(ACCOUNT_ID)["rows"][0]["drift_pct"] == 11.2


def test_salesforce_connector_is_read_only_even_with_write_scope(salesforce, monkeypatch):
    monkeypatch.setenv("ADVISOR_SCOPES", "crm:read,crm:write")
    with pytest.raises(desk.Refused, match="read only"):
        desk.save_note(ACCOUNT_ID, "Follow-up", "Thanks for meeting.")


def test_snowflake_sends_values_apart_from_sql(monkeypatch, tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    import jwt
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (tmp_path / "k.p8").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                      serialization.NoEncryption()))
    (tmp_path / "snowflake.json").write_text(json.dumps({"account": "org-acct", "user": "advisor_svc",
                                                         "role": "ADVISOR_READER", "warehouse": "ADVISOR_WH",
                                                         "key_file": str(tmp_path / "k.p8")}))
    seen = {}

    def post(url, json, headers, **kw):
        seen.update(body=json, headers=headers, url=url)
        return Reply({"data": [["stocks", "712000", "60"]]})

    monkeypatch.setattr(backends.httpx, "post", post)
    assert backends.SnowflakeWarehouse().positions("C001'; DROP TABLE X") == {"stocks": (712000.0, 60.0)}
    assert "DROP" not in seen["body"]["statement"]
    assert seen["body"]["role"] == "ADVISOR_READER"
    claims = jwt.decode(seen["headers"]["Authorization"].split()[1], key.public_key(), algorithms=["RS256"])
    assert claims["sub"] == "ORG-ACCT.ADVISOR_SVC" and claims["iss"].startswith(claims["sub"] + ".SHA256:")


def test_snowflake_setup_grants_only_select():
    grants = [line for line in snowflake_setup.sql("KEY").splitlines() if line.startswith("GRANT")]
    assert not any(word in " ".join(grants) for word in ("INSERT", "UPDATE", "DELETE", "ALL", "OWNERSHIP"))


def test_pkce_challenge_matches_verifier():
    import base64
    import hashlib
    verifier, challenge = salesforce_login.pkce()
    assert base64.urlsafe_b64decode(challenge + "=") == hashlib.sha256(verifier.encode()).digest()


def test_sign_in_listener_ignores_a_reply_it_did_not_start():
    import threading
    import time
    import urllib.request
    got = []
    thread = threading.Thread(target=lambda: got.append(salesforce_login.wait_for_code("mine")), daemon=True)
    thread.start()

    def hit(query):
        for _ in range(50):
            try:
                return urllib.request.urlopen(f"http://127.0.0.1:1717/callback?{query}", timeout=2).read()
            except OSError:
                time.sleep(0.1)

    hit("code=forged&state=other")
    hit("code=real&state=mine")
    thread.join(timeout=5)
    assert got == ["real"]
