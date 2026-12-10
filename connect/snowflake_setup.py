#!/usr/bin/env python3
"""Make a key pair and the SQL that builds a read-only Snowflake setup.

    python3 connect/snowflake_setup.py ORGNAME-ACCOUNTNAME

Writes the private key and settings to ~/.config/advisor-desk (mode 600) and prints SQL to
paste into a Snowflake worksheet. The SQL holds only the public key, which is not secret.
"""
import json
import os
import re
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]


def sql(public_key: str, firm: str = "northwind") -> str:
    clients = json.loads((ROOT / "firms" / firm / "clients.json").read_text())
    positions = json.loads((ROOT / "firms" / firm / "positions.json").read_text())
    rows = ",\n  ".join(f"('{c['id']}', '{asset}', {positions[c['id']].get(asset, 0)}, {pct})"
                        for c in clients for asset, pct in c["target_pct"].items())
    return f"""-- Run all of this once, as ACCOUNTADMIN (your own trial account).
CREATE WAREHOUSE IF NOT EXISTS ADVISOR_WH WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 INITIALLY_SUSPENDED = TRUE;
CREATE DATABASE IF NOT EXISTS ADVISOR_LAB;
CREATE OR REPLACE TABLE ADVISOR_LAB.PUBLIC.POSITIONS
  (CLIENT_KEY STRING, ASSET_CLASS STRING, MARKET_VALUE NUMBER(18,2), TARGET_PCT NUMBER(5,2));
INSERT INTO ADVISOR_LAB.PUBLIC.POSITIONS VALUES
  {rows};

-- Least privilege: this role can read one table and nothing else.
CREATE ROLE IF NOT EXISTS ADVISOR_READER;
GRANT USAGE ON WAREHOUSE ADVISOR_WH TO ROLE ADVISOR_READER;
GRANT USAGE ON DATABASE ADVISOR_LAB TO ROLE ADVISOR_READER;
GRANT USAGE ON SCHEMA ADVISOR_LAB.PUBLIC TO ROLE ADVISOR_READER;
GRANT SELECT ON TABLE ADVISOR_LAB.PUBLIC.POSITIONS TO ROLE ADVISOR_READER;

-- A service user signs in with a key pair, never a password.
CREATE USER IF NOT EXISTS ADVISOR_SVC TYPE = SERVICE DEFAULT_ROLE = ADVISOR_READER DEFAULT_WAREHOUSE = ADVISOR_WH;
ALTER USER ADVISOR_SVC SET RSA_PUBLIC_KEY = '{public_key}';
GRANT ROLE ADVISOR_READER TO USER ADVISOR_SVC;
"""


def main() -> None:
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_.-]+", sys.argv[1]):
        raise SystemExit(__doc__)
    folder = Path.home() / ".config" / "advisor-desk"
    folder.mkdir(parents=True, exist_ok=True)
    key_file = folder / "snowflake_key.p8"
    if not key_file.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
        with os.fdopen(os.open(key_file, os.O_WRONLY | os.O_CREAT, 0o600), "wb") as f:
            f.write(pem)
    private = serialization.load_pem_private_key(key_file.read_bytes(), password=None)
    public = private.public_key().public_bytes(serialization.Encoding.PEM,
                                               serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    (folder / "snowflake.json").write_text(json.dumps({
        "account": sys.argv[1], "user": "ADVISOR_SVC", "role": "ADVISOR_READER",
        "warehouse": "ADVISOR_WH", "key_file": str(key_file)}))
    print(sql("".join(public.strip().splitlines()[1:-1])))
    print("-- Then run: python3 connect/snowflake_check.py")


if __name__ == "__main__":
    main()
