"""Where the data really comes from. The tools stay the same; only the backend changes.

ADVISOR_CRM=salesforce        reads a real Salesforce org (OAuth with PKCE, signed in as you)
ADVISOR_WAREHOUSE=snowflake   reads real Snowflake (service user, key pair, read-only role)
Unset, both use the made-up JSON files. Connection settings live outside the repo.
"""
import base64
import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

import httpx

import policy

API = "v62.0"
SF_ID = re.compile(r"^[A-Za-z0-9]{15}([A-Za-z0-9]{3})?$")


def config_path(name: str) -> Path:
    return Path(os.environ.get("ADVISOR_CONFIG_DIR") or Path.home() / ".config" / "advisor-desk") / f"{name}.json"


def save_config(name: str, values: dict) -> None:
    """Replace the file in one step, readable by its owner only."""
    path = config_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")  # mkstemp creates it mode 600
    with os.fdopen(handle, "w") as out:
        json.dump(values, out)
    os.replace(temp, path)


def config(name: str) -> dict:
    path = config_path(name)
    if not path.exists():
        raise RuntimeError(f"{name} is not connected yet. See CONNECTORS.md.")
    return json.loads(path.read_text())


def load(name: str):
    return json.loads((policy.firm_dir() / name).read_text())


class DemoCRM:
    writable = True

    def find(self, name: str) -> list[dict]:
        return [{"id": c["id"], "name": c["name"]} for c in load("clients.json") if name.lower() in c["name"].lower()]

    def get(self, client_id: str) -> dict:
        for c in load("clients.json"):
            if c["id"] == client_id:
                return dict(c)
        raise LookupError(f"No client with id {client_id}. Use find_client first.")

    def key(self, client_id: str) -> str:
        return self.get(client_id)["id"]


class SalesforceCRM:
    writable = False  # this connector only reads

    def __init__(self):
        self.token = None

    def _login(self) -> None:
        c = config("salesforce")
        r = httpx.post(f"{c['login_url']}/services/oauth2/token", timeout=30, data={
            "grant_type": "refresh_token", "client_id": c["client_id"], "refresh_token": c["refresh_token"]})
        r.raise_for_status()
        reply = r.json()
        # With token rotation each refresh token works once, so keep the new one or the next sign-in fails.
        if reply.get("refresh_token"):
            save_config("salesforce", {**c, "refresh_token": reply["refresh_token"]})
        self.token, self.base = reply["access_token"], reply["instance_url"]

    def query(self, soql: str) -> list[dict]:
        for attempt in (1, 2):
            if not self.token:
                self._login()
            r = httpx.get(f"{self.base}/services/data/{API}/query", params={"q": soql}, timeout=30,
                          headers={"Authorization": f"Bearer {self.token}"})
            if r.status_code == 401 and attempt == 1:
                self.token = None  # expired: sign in again once
                continue
            r.raise_for_status()
            return r.json()["records"]

    @staticmethod
    def literal(text: str) -> str:
        """Stop a name from changing the query (SOQL injection)."""
        return text.replace("\\", "\\\\").replace("'", "\\'")

    def find(self, name: str) -> list[dict]:
        like = self.literal(name).replace("%", "\\%").replace("_", "\\_")
        rows = self.query(f"SELECT Id, Name FROM Account WHERE Name LIKE '%{like}%' ORDER BY Name LIMIT 10")
        return [{"id": r["Id"], "name": r["Name"]} for r in rows]

    def _account(self, client_id: str) -> dict:
        if not SF_ID.match(client_id):
            raise LookupError("That is not a Salesforce record id. Use find_client first.")
        rows = self.query("SELECT Id, Name, AccountNumber, Type, Industry, Description, LastActivityDate "
                          f"FROM Account WHERE Id = '{client_id}'")
        if not rows:
            raise LookupError(f"No client with id {client_id}.")
        return rows[0]

    def get(self, client_id: str) -> dict:
        a = self._account(client_id)
        number = a.get("AccountNumber") or ""
        return {"id": a["Id"], "name": a["Name"], "type": a.get("Type"), "industry": a.get("Industry"),
                "notes": a.get("Description") or "", "last_activity": a.get("LastActivityDate"),
                "account_number": number}

    def key(self, client_id: str) -> str:
        """The id the warehouse knows this client by: Salesforce's Account Number field."""
        return self._account(client_id).get("AccountNumber") or ""


class DemoWarehouse:
    def positions(self, key: str) -> dict:
        """{asset: (value, target_pct)}"""
        held = load("positions.json").get(key)
        target = next((c["target_pct"] for c in load("clients.json") if c["id"] == key), None)
        if held is None or target is None:
            return {}
        # A holding with no target still counts toward the total, with a target of zero.
        return {asset: (held.get(asset, 0), target.get(asset, 0)) for asset in {**target, **held}}


class SnowflakeWarehouse:
    SQL = "SELECT ASSET_CLASS, MARKET_VALUE, TARGET_PCT FROM ADVISOR_LAB.PUBLIC.POSITIONS WHERE CLIENT_KEY = ?"

    @staticmethod
    def jwt_for(account: str, user: str, private_key_pem: bytes) -> str:
        import jwt
        from cryptography.hazmat.primitives import serialization
        private = serialization.load_pem_private_key(private_key_pem, password=None)
        der = private.public_key().public_bytes(serialization.Encoding.DER,
                                                serialization.PublicFormat.SubjectPublicKeyInfo)
        subject = f"{account.split('.')[0].upper()}.{user.upper()}"
        fingerprint = base64.b64encode(hashlib.sha256(der).digest()).decode()
        now = int(time.time())
        return jwt.encode({"iss": f"{subject}.SHA256:{fingerprint}", "sub": subject, "iat": now, "exp": now + 3000},
                          private, algorithm="RS256")

    def run(self, statement: str, *params: str) -> list[list]:
        c = config("snowflake")
        token = self.jwt_for(c["account"], c["user"], Path(c["key_file"]).read_bytes())
        body = {"statement": statement, "timeout": 30, "warehouse": c["warehouse"], "role": c["role"]}
        if params:  # values travel separately from the SQL, so they can never become SQL
            body["bindings"] = {str(i): {"type": "TEXT", "value": v} for i, v in enumerate(params, 1)}
        host = f"{c['account'].replace('_', '-').lower()}.snowflakecomputing.com"
        r = httpx.post(f"https://{host}/api/v2/statements", json=body, timeout=60,
                       headers={"Authorization": f"Bearer {token}",
                                "X-Snowflake-Authorization-Token-Type": "KEYPAIR_JWT",
                                "Accept": "application/json", "User-Agent": "advisor-desk-practice/0.1"})
        if r.status_code != 200:
            raise RuntimeError(f"Snowflake refused ({r.status_code}): {r.json().get('message', '')[:200]}")
        return r.json().get("data", [])

    def positions(self, key: str) -> dict:
        return {asset: (float(value), float(target)) for asset, value, target in self.run(self.SQL, key)}


def crm():
    return SalesforceCRM() if os.environ.get("ADVISOR_CRM") == "salesforce" else DemoCRM()


def warehouse():
    return SnowflakeWarehouse() if os.environ.get("ADVISOR_WAREHOUSE") == "snowflake" else DemoWarehouse()
